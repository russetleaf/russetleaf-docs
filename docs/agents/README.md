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
| Ask the operator first (`#ask-the-operator-first`) | The five reserved categories and the brief form; The agent decides the rest; Before recording a choice as its own; A point with one sensible answer is not a decision; A decision that rests on a standard quotes it; An accepted deviation is recorded as controlled |
| Working in the repo (`#working-in-the-repo`) | Fix related gaps in the same change; Document at once; Send each rule the operator gives to its layer; Record deferred work; Record decisions; Work on a branch and open a pull request; Merge a non-production pull request; Background agents' branches start with `agent/`; Prefer open-source tools; Keep the security governance current; Write every procedure for a build from scratch; Commit after each finished file or step |
| Agents (`#agents`) | The defined agents; Branches built in parallel merge one at a time; Track agent hours |
| Hand-offs to the operator (`#hand-offs-to-the-operator`) | Steps for the operator follow the `handoff` skill and the style guide; A script that changes a system is a procedure |
| Engineering practice (`#engineering-practice`) | Trace every contact; Trace every automatic update; Create a credential with the permissions of every planned step that uses it; Start anything that waits on others; Reminders are desktop notifications |
| Bash scripts (`#bash-scripts`) | The bash script standard (template, shared library, bats tests, checks, Python for data) |
| Documentation (`#documentation`) | The documentation style guide (style, names, references, ADRs, plan format, recurring costs, setup guides, runbooks) |
| License (`#license`) | The GPL v3.0 license line, the reserved name and logo, and that third-party files keep their own license (each repo lists its own exceptions) |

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

`AGENTS.md` is kept under **24 KiB**, which leaves room under Codex's default `project_doc_max_bytes` of 32 KiB for nested files and a user's own instructions ([ADR 1068](../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md)). `tools/check_agents_size.py` runs in pre-commit and prints the size; it warns for now and becomes a failure in the change that confirms the file is under the budget. A rule that does not fit moves to another layer; it is never dropped.

## Agents

The four agents defined in `.claude/agents/` in `russetleaf-docs`:

| Agent | Writes | What it does |
|---|---|---|
| `prep` | Yes, in its own worktree | Builds one plan step's work that needs neither the operator nor the cluster |
| `reviewer` | No | Reads every prep branch and agent pull request against `AGENTS.md`, the standards and the spec, and runs the checks; its report is evidence, never an approval |
| `scanner` | No | Lists every open task in the five repos that needs neither the operator's decision, the operator's hands nor the cluster |
| `verifier` | No | Checks every procedure for the operator against the vendor's documentation, and supplies the quoted passage of every standard a decision rests on |

Claude Code's built-in `web-fetch` agent stands in for a missing web-fetch tool and only reads pages.

## Hooks

Configured in `.claude/settings.json`; each module's docstring and its tests in `tools/tests/` describe exactly what it checks:

| Hook | Event | What it enforces |
|---|---|---|
| `tools/claude_activity_hook.py` | Tool calls | Records activity for time tracking |
| `tools/claude_agents_inhibit.py` | `SessionStart` | Keeps the workstation awake while agents run |
| `tools/claude_bash_hook.py` | After a shell file is edited | The bash script standard's checks |
| `tools/claude_doc_hook.py` | After a Markdown file is edited | The documentation style guide's checks |
| `tools/claude_guard_hook.py` | `PreToolUse` on Bash and the file tools | Git over SSH, credential files, credential text on command lines (and, once its pull request is merged, no merge of a production change) |
| `tools/claude_open_items_hook.py` | `Stop` | The **Open items** section, the background count and pacing floor, the usage stop, the hand-off copy and logging rules, and the decision-brief form |
| `tools/claude_timew_hook.py` | Session events | Timewarrior tags |
| `tools/claude_usage.py` | Status line and `UserPromptSubmit` | Saves usage figures, shows the pacing segment, computes the stop |

## Skills

| Skill | Where | Used when |
|---|---|---|
| `handoff` | `.agents/skills/handoff/SKILL.md`, linked as `.claude/skills/handoff` | Giving the operator steps, commands, a hand-off or a clipboard copy |

## State files

Kept in `~/.local/state/russetleaf/`, outside the repos, by the Claude Code session ([`CLAUDE.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/CLAUDE.md)):

| File | Holds |
|---|---|
| `agents-status.md` | The agents running, queued and finished |
| `handoff/step-<n>.log` | The output of each copied hand-off block, deleted at the end of the session |
| `independent-work.md` | The scanner's latest list, with the time of its run |
| `open-items.md` | Every open item and the ranked **Decisions** section; copied to `russetleaf-agent-state` |
| `resume.md` | The resume point after a usage stop; copied to `russetleaf-agent-state` |
| `usage.json`, `usage-history.json`, `usage-threshold` | The usage figures, the last hour of samples and the operator's threshold override |

## Decision briefs

Every decision put to the operator, in a chat, a spec's Decisions section or anywhere else, is its own brief, never several decisions folded into one, with these parts in this order (`AGENTS.md`, "Ask the operator first"; decision log, 2026-12-27):

1. **Decision N of M: <title>**, and **The problem:** what is being built and why a choice is needed.
2. **The standard:** passages quoted word for word, each with its URL, read in this session (by the agent or the verifier), from the industry and security standards that apply (such as NIST SP 800-53, SP 800-190 and the Cybersecurity Framework, the CIS Controls and CIS Benchmarks, ISO/IEC 27001 and 27002, OWASP, the NSA and CISA hardening guidance, and the AWS Security Reference Architecture), alongside the vendor's own documentation, and how comparable production systems handle the question. A vendor's product documentation alone is not enough when an industry standard covers the question. "Common practice", "usually" or a claim from memory is never a standard. When no industry standard applies, write "No industry standard found" and name the sources searched; when the vendor has no guidance either, write "No vendor guidance found" and name the pages searched.
3. **Options:** at least two, labeled A, B, C. Each gives what gets built, its cost (hours and money), its risk, the work it leaves for later, and any departure from a standard, the plan or an ADR, named, or "none".
4. **Recommendation:** one option, and why, tied to the quoted standard.

Decisions are put one per reply, in the order the work needs them, each answerable on its own, and the answers are recorded in the spec. A recommendation is checked again when a fact behind it changes, and the brief says what changed. For Claude Code, `tools/claude_open_items_hook.py` sends back a reply with a "Decision" heading that lacks a quoted passage with a URL, Options A and B, or a Recommendation (see its docstring).

## The agent-state repository

The private repo `russetleaf-agent-state` holds session state only (`resume.md`, `open-items.md` and the agents' reports), never a secret, password, token or account ID; it is Internal under the [security policy](../security/policy.md)'s classification (decision log, 2026-12-28). It is the one repo whose `main` takes the agents' signed commits directly, with no pull request, under rulesets written in `russetleaf-infra` and applied with the agent push credential's rulesets: signed commits, no force pushes, no deletion and no workflow files, with the operator the only bypass actor ([step 1.2 spec](../specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository), decision 1, answered 2026-12-29). Whether it has a GitLab mirror waits for the operator (the same spec's decision 2).

## What stays in an agent's memory

A rule never lives only in an agent's private memory. Only these are kept in memory alone:

- **Progress and session state:** what is in progress, open questions, next steps and pending decisions (decisions themselves go in the decision log).
- **Habits of one tool's chat interface** that mean nothing to a person or another tool.
- **Rules already enforced by code,** with a pointer to the code; the decision behind it is still in the decision log.
- **Personal matters outside the project,** which never go in the public repo.
- **Anything the operator says is for memory only.**

## Rule index

Every rule and where it lives. "Hook" names the module that enforces it for Claude Code.

| Rule | Lives in | Enforced by |
|---|---|---|
| Agents are limited by decisions, not by number | `CLAUDE.md` | None |
| Agent-only turns are quiet | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| Background work is paced to the usage windows | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/claude_usage.py` |
| Bash script standard | [Bash script standard](../standards/bash.md) | `tools/check_bash_style.py`, `tools/claude_bash_hook.py`, CI |
| Bitwarden is unlocked once per terminal | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Briefs are kept ready | `CLAUDE.md` | None |
| Commit after each finished file or step | `AGENTS.md` | None |
| Console steps follow the screen | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Copied one step at a time, the copy checked | `handoff` skill | `tools/claude_open_items_hook.py` |
| Decision brief form | This page ([Decision briefs](#decision-briefs)), pointed to from `AGENTS.md` (Ask the operator first) | `tools/claude_open_items_hook.py` |
| A departure stops before it is written as accepted | `AGENTS.md` (Ask the operator first, category 2) | None |
| The agent-state repository's rules | This page ([The agent-state repository](#the-agent-state-repository)) | Its rulesets |
| Never route around a refusal | `AGENTS.md` | None |
| OpenTofu plans for review | `handoff` skill | `tools/check_plan.py` |
| Decisions cascade | `CLAUDE.md` | None |
| Document at once | `AGENTS.md` | None |
| Every Bitwarden item is checked once it is saved | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Every password prompt is named exactly | [Documentation style guide](../standards/documentation.md#setup-guides) | None |
| Fix related gaps in the same change | `AGENTS.md` | None |
| Git over SSH with the security keys | `AGENTS.md` | `tools/claude_guard_hook.py` |
| Lookups the agent can do are not handed over | `handoff` skill | None |
| Merge a non-production pull request; never a production change | `AGENTS.md` | `tools/claude_guard_hook.py` (pending its pull request), the `main` rulesets |
| No agent finishes with a background shell running | `CLAUDE.md` | None |
| Open items section | `CLAUDE.md` | `tools/claude_open_items_hook.py` |
| Readable in a terminal | `handoff` skill | None |
| Record decisions; record deferred work | `AGENTS.md` | `tools/check_improvement_ids.py` (IDs only) |
| A reply sent back by a hook is never repeated | `CLAUDE.md` | None |
| Safe to paste, with the logging wrapper | [Documentation style guide](../standards/documentation.md#setup-guides), `handoff` skill | `tools/claude_open_items_hook.py` |
| Secrets never pass through a session | `AGENTS.md` | `tools/check_plan.py` (plans) |
| Send each rule to its layer | `AGENTS.md` | `tools/check_agents_size.py` (size only) |
| Size of `AGENTS.md` | This page, [ADR 1068](../phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md) | `tools/check_agents_size.py` |
| The main session never blocks | `CLAUDE.md` | None |
| Third-party licenses: the Kyverno library files and the four policies adapted from it under the Apache License 2.0 | `russetleaf-gitops`'s `AGENTS.md`, and `russetleaf-docs`'s `AGENTS.md` until `russetleaf-gitops` pull request #145 merges | None |
| Text that names a credential goes in a Markdown file | `AGENTS.md` | `tools/claude_guard_hook.py` |
| Never print a credential file | `AGENTS.md` | `tools/claude_guard_hook.py`, `permissions.deny` |
| Work stops before a usage limit and resumes by itself | `CLAUDE.md` | `tools/claude_open_items_hook.py`, `tools/claude_usage.py` |
| Written out in full, with full URLs | [Documentation style guide](../standards/documentation.md#setup-guides), `handoff` skill | None |
