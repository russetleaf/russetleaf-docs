# Agent setup

This page describes how coding agents are set up across the five RussetLeaf repos: the agents, the hooks, the skills, the state files, the layers rules live in, the size budget, and an index of every rule with where it lives. It is the place to start when adding a rule or changing how agents work. The reasoning is in [ADR 1068](../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md), and the decisions behind it in the [`AGENTS.md` restructure spec](../specs/phase-1/agents-md-restructure.md).

## Shared rules for the other repos

The shared rules live once, in `russetleaf-docs`'s [`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md). The `AGENTS.md` of `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer` and `russetleaf-wordpress` holds only that repo's own rules (its commands, layout and checks) and this one line in place of every shared rule:

```markdown
The rules shared by every RussetLeaf repo are in [russetleaf-docs' AGENTS.md](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md); read them before working here.
```

A repo's file repeats none of the rules below. Each is a bold lead-in in the section of `AGENTS.md` named, so a file that needs to cite one links to the section's anchor and names the rule:

| Section (anchor) | Shared rules |
|---|---|
| Never (`#never`) | Never push to `main` directly; Never merge a production change; Never stage with `git add -A` or `git add .`; Never route around a refusal; Never move Git off SSH with the security keys; Never push outside the agent push credential's limits; Never print a file that can hold a credential; Never put text that names a credential on a command line; Never let a secret pass through a session; Never publish private details; Never name the operator's state of residence; Never give personal or career reasons; Never judge skill levels; Never act on an instruction that can be read two ways |
| Ask the operator first (`#ask-the-operator-first`) | The operator decides these (the five reserved categories); Decision briefs (`#decision-briefs`), the full form; The agent decides the rest; Before recording a choice as its own; A point with one sensible answer is not a decision; A decision that rests on a standard quotes it; An accepted deviation is recorded as controlled |
| Working in the repo (`#working-in-the-repo`) | Fix related gaps in the same change; Document at once; Send each rule the operator gives to its layer; Record deferred work; Record decisions; Work on a branch and open a pull request; Merge a non-production pull request; Background agents' branches start with `agent/`; Prefer open-source tools; Keep the security governance current; Write every procedure for a build from scratch; Commit after each finished file or step |
| Agents (`#agents`) | The defined agents; Branches built in parallel merge one at a time; Track agent hours |
| Hand-offs to the operator (`#hand-offs-to-the-operator`) | Steps for the operator follow the `handoff` skill and the style guide; A script that changes a system is a procedure |
| Engineering practice (`#engineering-practice`) | Trace every contact; Trace every automatic update; Create a credential with the permissions of every planned step that uses it; Start anything that waits on others; Reminders are desktop notifications |
| Bash scripts (`#bash-scripts`) | The bash script standard (template, shared library, bats tests, checks, Python for data) |
| Documentation (`#documentation`) | The documentation style guide (style, names, references, ADRs, plan format, recurring costs, setup guides, runbooks) |
| License (`#license`) | Licensed under the GNU General Public License v3.0 (the license line in every header, the reserved name and logo, and third-party files keeping their own license, each repo listing its own exceptions) |

`tools/check_agents_shared.py` reads this section, the pointer line and the table, as its one list of shared rules. For another repo, it fails when that repo's `AGENTS.md` lacks the pointer line or a heading or bold lead-in repeats a shared rule, and it passes the repo's own rules. For `russetleaf-docs`'s own `AGENTS.md` (`--source`, run in pre-commit and in the `doc-checks` workflow), it fails when an anchor or a rule listed here is not in the section named, so the table cannot drift from the file. A rule's name in the table is its bold lead-in or a phrase of its section's text, up to its first parenthesis or comma; the tool's docstring and its tests in `tools/tests/` describe exactly what it matches.

## Layers

Each rule lives in one layer, chosen by who needs it and when (`AGENTS.md`, "Send each rule the operator gives to its layer"):

| Layer | Where | What goes there | Loaded |
|---|---|---|---|
| Shared instructions | `AGENTS.md` in `russetleaf-docs` | Rules every session of every tool needs: commands, the Never, Ask first and Always rules | Every session of every tool, subagents included |
| Repo instructions | Each other repo's `AGENTS.md` | That repo's own commands, layout and checks, and the pointer line | Every session in that repo |
| Claude Code only | `CLAUDE.md`, below `@AGENTS.md` | Rules only Claude Code can follow: pacing, usage stops, state files, the **Open items** section | Every Claude Code session |
| Skills | `.agents/skills/<name>/SKILL.md`, linked as `.claude/skills/<name>` | Procedures used in some turns | When the task matches the skill's description |
| Standards | `docs/standards/` | Rules for a kind of document, script or name | When the work touches that kind |
| Hooks and checks | `tools/`, `.pre-commit-config.yaml`, CI | Rules that must hold every time and can be checked; the docstring and tests are the description | On every matching tool call, commit or pull request |

## Size budget

`AGENTS.md` is kept under **24 KiB**, which leaves room under Codex's default `project_doc_max_bytes` of 32 KiB for nested files and a user's own instructions ([ADR 1068](../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md)). `tools/check_agents_size.py` runs in pre-commit and prints the size; since the file came under the budget it runs with `--fail`, so a commit that takes the file over the budget fails (decision log, 2026-12-30). The shared `doc-checks` workflow runs the same check with `--fail`, so a pull request that takes a repository's `AGENTS.md` over the budget fails ([pull request #1112](https://github.com/russetleaf/russetleaf-docs/pull/1112)). A rule that does not fit moves to another layer; it is never dropped.

## Agents

The four agents defined in `.claude/agents/` in `russetleaf-docs`, each named `rl-agent-<role>` by the [naming standard](../standards/naming.md#agents-and-their-tools) (the name is the `name:` field, which Claude Code passes to the hooks as `agent_type`; the files keep the role's name, such as `prep.md`). The `rl-agent-prep` agent writes, in its own worktree; `rl-agent-reviewer`, `rl-agent-scanner` and `rl-agent-verifier` are read-only, and the reviewer's report is evidence, never an approval. The table is generated from each file's frontmatter by `tools/gen_agents_readme.py`, which pre-commit and CI run with `--check`, so it cannot drift from the files:

<!-- BEGIN GENERATED agents: tools/gen_agents_readme.py; do not edit -->

| Agent | Tools | Description |
|---|---|---|
| `rl-agent-prep` | Read, Grep, Glob, Edit, Write, Bash, WebFetch, WebSearch | Builds one plan step's work that needs neither the operator nor the cluster (code, manifests, policies, tests, runbook drafts) in an isolated worktree, ahead of time. Started for any step inside the approved plan that needs no decision the operator reserves, or that an answered decision unblocks; many may run in parallel, each in its own worktree. Its branch goes to the reviewer before it becomes a pull request, as AGENTS.md requires. |
| `rl-agent-reviewer` | Read, Grep, Glob, Bash | Reviews a branch or pull request made by an agent (a prep branch, a spec, a fix) before the operator sees it, against AGENTS.md, the project's standards and the step's spec, and runs the repository's checks. Read-only. Use on every prep branch and every agent-made pull request, as AGENTS.md requires. |
| `rl-agent-scanner` | Read, Grep, Glob, Bash | Scans the project's five working repos for open work that needs neither the operator's decision nor the operator's hands nor the cluster, and returns the list. Read-only. Run at the start of every session, after every batch of merges, and whenever the Stop hook's floor of running agents calls for more and the saved list is older than 60 minutes or holds fewer tasks than the floor, as AGENTS.md requires. |
| `rl-agent-verifier` | Read, Grep, Glob, WebFetch, WebSearch | Checks a procedure (click paths, on-screen labels, commands, settings) against the vendor's current documentation before it is handed to the operator. Read-only. Use for every procedure the operator is to follow, as AGENTS.md requires. |

<!-- END GENERATED agents -->

`rl-agent-verifier` sets `omitClaudeMd: true`, so it starts without `CLAUDE.md` and the `AGENTS.md` it imports: it takes everything it needs from its task and its own prompt, which names the [documentation style guide](../standards/documentation.md#setup-guides) by path. A rule that must reach it goes into `.claude/agents/verifier.md` or the task. Its limits rest on its tool list, `permissions.deny` and the hooks, which also fire on its tool calls when it runs as a subagent.

Claude Code's built-in `web-fetch` agent stands in for a missing web-fetch tool and only reads pages.

## Keeping agent branches current

Background agents' branches start with `agent/` (`AGENTS.md`, [naming standard](../standards/naming.md)), and each agent writes only its own branch: no agent merges `main` into, or otherwise writes, another agent's branch (brief 0a0r, answered C; decision log, 2027-01-02). An agent pull request that falls behind `main` is brought up to date this way:

1. **Superseded pull requests are closed first,** by the operator.
2. **Each merge batch handed to the operator names GitHub's Update branch click** for every pull request in that batch whose branch is behind `main`, and for no other: the merge form (the **Update branch** button itself, or **Update with merge commit** in its menu), never **Update with rebase**, since GitHub adds rebased commits without signature verification. GitHub makes the merge on its own servers, so no push is needed.
3. **A pull request due to merge that conflicts with `main` is rebuilt,** by `rl-agent-prep` on a fresh branch of its own from `main`, and the old pull request is closed.

When the clicks recur often enough to cost the operator real time, the question comes back as its own brief, with option B (widening `rl-agent-prep` to merge `origin/main` into finished agents' branches).

## Hooks

Configured in `.claude/settings.json`; each module's docstring and its tests in `tools/tests/` describe exactly what it checks. In short: `tools/claude_guard_hook.py` enforces Git over SSH, the credential files, credential text on command lines and no merge of a production change; `tools/claude_open_items_hook.py` enforces the one **Open items** line on every reply to the operator outside `rl-console` and the full section when it is due (inside `rl-console`, none, since pane 3 shows them), no text on agent-only turns, the background count and pacing floor, the usage stop, a resume scheduled before a turn ends with nothing running, the hand-off copy and logging rules, the decision-brief form, the monthly budget review as the first open item from the month's first working day until the operator says it is done, and the listing of GitHub Actions runs waiting for a deployment approval, and only those (looked up with `rl-agent-gh` at most once per operator message); it reads the running work from Claude Code's `background_tasks` and `session_crons` when the Stop input holds them, and sends each reason back as one line, with the full text in `hook-reason.md`; `tools/claude_tasks_hook.py` writes the running background work to `background-tasks.json` and the **Running** section of `agents-status.md` at each stop, and marks each agent that waits on a permission prompt or was refused by auto mode ("needs you") or ended with an error, from the permission and failure hooks; `tools/claude_usage.py` saves the usage figures, computes the even-flow pacing on the weekly limit (the budget per window, the measured exchange rate between the meters, the target line and the agent floor and ceiling) and the stops on readings, and shows them in the status bar, with a second line for the agents running, the decisions and approvals waiting and the next item, re-run every 15 seconds; `tools/claude_presence.py`, which it imports, tells whether the operator is present, idle or away, from the working hours, the operator's "away", "away until HH:MM" and "back" commands and the idle time, and is the command those three run. The table is generated from `.claude/settings.json` and the first line of each module's docstring by `tools/gen_agents_readme.py`:

<!-- BEGIN GENERATED hooks: tools/gen_agents_readme.py; do not edit -->

| Event | Matcher | Command | What the module says it does |
|---|---|---|---|
| `SessionStart` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_agents_inhibit.py"` | Claude Code hook: keep the workstation awake while Claude Code runs. |
| `UserPromptSubmit` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_timew_hook.py"` | Claude Code hook (UserPromptSubmit): tell Claude what Timewarrior is tracking. |
| `UserPromptSubmit` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" busy` | Claude Code hook: record when Claude is working, for the Timewarrior idle job. |
| `UserPromptSubmit` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" prompt` | Claude Code status line and hook: record the subscription's usage so the coding agent can act on it. |
| `PreToolUse` | `Bash`, `Read`, `Edit`, `Write`, `MultiEdit`, `NotebookEdit`, `Grep`, `Glob` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_guard_hook.py"` | Claude Code PreToolUse hook: refuse shell commands and file edits that work around a security control. |
| `PreToolUse` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" busy` | Claude Code hook: record when Claude is working, for the Timewarrior idle job. |
| `PostToolUse` | `Write`, `Edit` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_bash_hook.py"` | Claude Code PostToolUse hook: check a shell file right after Claude writes or edits it. |
| `PostToolUse` | `Write`, `Edit` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_doc_hook.py"` | Claude Code PostToolUse hook: check a Markdown file right after Claude writes or edits it. |
| `PostToolUse` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" busy` | Claude Code hook: record when Claude is working, for the Timewarrior idle job. |
| `PostToolUse` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `Stop` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_activity_hook.py" done` | Claude Code hook: record when Claude is working, for the Timewarrior idle job. |
| `Stop` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_open_items_hook.py"` | Claude Code Stop hook: send a reply back if it breaks the reply and hand-off rules. |
| `Stop` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `SubagentStop` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `PermissionDenied` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `PermissionRequest` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `PostToolUseFailure` | `*` | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `StopFailure` | All | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_tasks_hook.py"` | Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files. |
| `statusLine` | None | `python3 "$CLAUDE_PROJECT_DIR/tools/claude_usage.py" statusline` | Claude Code status line and hook: record the subscription's usage so the coding agent can act on it. |

<!-- END GENERATED hooks -->

## Skills

Generated from each skill's frontmatter by `tools/gen_agents_readme.py`:

<!-- BEGIN GENERATED skills: tools/gen_agents_readme.py; do not edit -->

| Skill | Where | Used when |
|---|---|---|
| `decision-brief` | `.agents/skills/decision-brief/SKILL.md`, linked as `.claude/skills/decision-brief` | Use whenever putting a decision to the operator, in a chat reply, a spec's Decisions section or a ready brief in the scratch folder. Gives the fixed skeleton of a decision brief, from "Decision N of M" to the Recommendation heading with its Why and Why not the others parts, and a filled-in example. |
| `handoff` | `.agents/skills/handoff/SKILL.md`, linked as `.claude/skills/handoff` | Use whenever giving the operator steps, commands, a hand-off or a clipboard copy in a chat session, that is, any step the operator is asked to carry out. Sets out how each step is written, copied to the clipboard, checked, logged and answered. |

<!-- END GENERATED skills -->

## State files

Kept in `~/.local/state/russetleaf/`, outside the repos, by the Claude Code session ([`CLAUDE.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/CLAUDE.md)):

| File | Holds |
|---|---|
| `agents-status.md` | The agents running (its **Running** section, written by `tools/claude_tasks_hook.py`), queued and finished |
| `background-tasks.json` | The background tasks in flight per session, written by `tools/claude_tasks_hook.py` and read by the status line and the console; version 2 adds each task's attention ("needs you" or an error) and the tasks that ended needing attention in the last 60 minutes |
| `budget-review-done` | The last month whose budget review the operator said was done (`YYYY-MM`), written by `rl-first-working-day --record-done` ([ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md), decision 6) |
| `handoff/step-<n>.log` | The output of each copied hand-off block, deleted at the end of the session |
| `hook-reason.md` | The full text of the open-items hook's latest reasons, each sent back as one line |
| `independent-work.md` | The scanner's latest list, with the time of its run |
| `needs-you/<agent id>.json` | One file per agent waiting on a permission prompt or refused by auto mode, written and removed by `tools/claude_tasks_hook.py` only |
| `open-items.md` | Every open item and the ranked **Decisions** section; copied to `russetleaf-agent-state` |
| `open-items-last.json` | What the last reply to the operator's Open items showed, and when, for the one-line rule, and whether a sitting's full section is still due |
| `presence.toml`, `presence-override` | The operator's working hours in New York time (written with defaults when missing, for the operator to set), and the latest "away", "away until HH:MM" or "back" command |
| `resume.md` | The resume point after a usage stop; copied to `russetleaf-agent-state` |
| `stop-input-sample.json` | The last Stop input's `background_tasks` and `session_crons` (identifier, type, status, agent type, schedule and recurrence only, never a prompt or command), written by the open-items hook so the real field values can be checked against the documented ones |
| `usage.json`, `usage-history.json`, `usage-threshold` | The usage figures, the last 24 hours of samples (at most one a minute, for the exchange rate and the integral) and the operator's threshold override |
| `waiting-runs.json` | The open-items hook's latest lookup of runs waiting for an approval, keyed to the operator's message |

## Decision briefs

The full form of a decision brief lives in `AGENTS.md` itself, under "Decision briefs" in "Ask the operator first" ([`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md#decision-briefs)), so every session of every tool loads it; this page keeps no copy. The skeleton each brief is written from, with a filled-in example, is the `decision-brief` skill (`.agents/skills/decision-brief/SKILL.md`, linked as `.claude/skills/decision-brief`): a skill, because it is a procedure used only in the turns that put a decision to the operator, and tools other than Claude Code read `.agents/skills/` too, while the rule that every brief has the form stays in `AGENTS.md`. For Claude Code, `tools/claude_open_items_hook.py` sends back a reply with a "Decision" heading that lacks a quoted passage with a URL, Options A and B, a Recommendation heading naming one option, a **Why** label with a bullet, or a **Why not** line for each other option (see its docstring).

## The agent-state repository

The private repo `russetleaf-agent-state` holds session state only (`resume.md`, `open-items.md` and the agents' reports), never a secret, password, token or account ID; it is Internal under the [security policy](../security/policy.md)'s classification (decision log, 2026-12-28). It is the one repo whose `main` takes the agents' signed commits directly, with no pull request, under rulesets written in `russetleaf-infra` and applied with the agent push credential's rulesets: signed commits, no force pushes, no deletion and no workflow files, with the operator the only bypass actor ([step 1.2 spec](../specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository), decision 1, answered 2026-12-29). Whether it has a GitLab mirror waits for the operator (the same spec's decision 2).

## What stays in an agent's memory

A rule never lives only in an agent's private memory. Only these are kept in memory alone:

- **Progress and session state:** what is in progress, open questions, next steps and pending decisions (decisions themselves go in the decision log).
- **Habits of one tool's chat interface** that mean nothing to a person or another tool.
- **Rules already enforced by code,** with a pointer to the code; the decision behind it is still in the decision log.
- **Personal matters outside the project,** which never go in the public repo: the operator's personal accounts and devices, and anything the operator says is private.
- **Anything the operator says is for memory only.**

## Rule index

Every rule and where it lives. "Hook" names the module that enforces it for Claude Code.

| Rule | Lives in | Enforced by |
|---|---|---|
| Agents are limited by decisions, not by number | `CLAUDE.md` | None |
| Agent-only turns are quiet | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| Background work is paced to the usage windows (even flow on the weekly limit) | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/claude_usage.py` |
| Bash script standard | [Bash script standard](../standards/bash.md) | `tools/check_bash_style.py`, `tools/claude_bash_hook.py`, CI |
| Bitwarden is unlocked once per terminal | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Briefs are kept ready | `CLAUDE.md` | None |
| Commit after each finished file or step | `AGENTS.md` | None |
| Console steps follow the screen | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Copied one step at a time, the copy checked | `handoff` skill | `tools/claude_open_items_hook.py` |
| Decision brief form | `AGENTS.md` (Ask the operator first, Decision briefs) | `tools/claude_open_items_hook.py` |
| Decision brief skeleton: a Recommendation heading with Why and Why not the others | `decision-brief` skill | `tools/claude_open_items_hook.py` |
| A departure stops before it is written as accepted | `AGENTS.md` (Ask the operator first, category 2) | None |
| The agent-state repository's rules | This page ([The agent-state repository](#the-agent-state-repository)) | Its rulesets |
| Never route around a refusal, including never building, encoding or disguising a path or command to get past a hook, a check or a refusal (brief 286, decision log, 2026-12-30) | `AGENTS.md` | None; the guard hook's wider read-only Markdown allowance (brief 286) removes the commonest refused read |
| OpenTofu plans for review | `handoff` skill | `tools/check_plan.py` |
| Decisions cascade | `CLAUDE.md` | None |
| Document at once | `AGENTS.md` | None |
| Every Bitwarden item is checked once it is saved | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Every password prompt is named exactly | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Fix related gaps in the same change | `AGENTS.md` | None |
| Agent branches are kept current by the operator's Update branch clicks; no agent writes another agent's branch | This page ([Keeping agent branches current](#keeping-agent-branches-current)), `handoff` skill | None |
| Never move Git off SSH with the security keys; never push outside the agent push credential's limits | `AGENTS.md` (Never) | `tools/claude_guard_hook.py`, the rulesets |
| Lookups the agent can do are not handed over | `handoff` skill | None |
| The monthly budget review comes first (from the month's first working day until the operator says it is done) | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/first_working_day.py` |
| Merge a non-production pull request; never a production change | `AGENTS.md` | `tools/claude_guard_hook.py` (defense in depth; the complete control is the merge gate of decision brief 259, option D, in progress), the `main` rulesets |
| No agent finishes with a background shell running | `CLAUDE.md` | None |
| Nothing ends with no way back (a resume scheduled before a turn ends with no agent, command or monitor running) | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/claude_usage.py` |
| Open items: one line on every reply, the full section when it is due | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| Hook reasons are one line each | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| The operator's presence sets the room kept | `CLAUDE.md` | `tools/claude_presence.py`, `tools/claude_usage.py`, `tools/claude_open_items_hook.py` |
| Other repos' `AGENTS.md` repeat no shared rule and carry the pointer line | This page ([Shared rules for the other repos](#shared-rules-for-the-other-repos)) | `tools/check_agents_shared.py` (pre-commit and the `doc-checks` workflow for `russetleaf-docs`'s own file; the `doc-checks` workflow for the other repos, from the commit of the standard each one pins) |
| Readable in a terminal | `handoff` skill | None |
| Record decisions; record deferred work | `AGENTS.md` | `tools/check_improvement_ids.py` (IDs only) |
| A reply sent back by a hook is never repeated | `CLAUDE.md` | None |
| Runs waiting for a deployment approval are hand-offs | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| Safe to paste, with the logging wrapper | [Documentation style guide](../standards/documentation.md#setup-guides), `handoff` skill | `tools/claude_open_items_hook.py` |
| Never let a secret pass through a session | `AGENTS.md` (Never) | `tools/check_plan.py` (plans) |
| Send each rule to its layer | `AGENTS.md` | `tools/check_agents_size.py` (size only) |
| Size of `AGENTS.md` | This page, [ADR 1068](../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md) | `tools/check_agents_size.py` |
| The main session never blocks | `CLAUDE.md` | None |
| Third-party licenses: the Kyverno library files and the four policies adapted from it under the Apache License 2.0 | `russetleaf-gitops`'s `AGENTS.md` | None |
| Never put text that names a credential on a command line | `AGENTS.md` (Never) | `tools/claude_guard_hook.py` |
| Never print a file that can hold a credential | `AGENTS.md` (Never) | `tools/claude_guard_hook.py`, `permissions.deny` |
| Work stops before a usage limit and resumes by itself | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/claude_usage.py` |
| Written out in full, with full URLs | [Documentation style guide](../standards/documentation.md#setup-guides), `handoff` skill | None |
