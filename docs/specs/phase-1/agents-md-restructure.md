# Spec: The `AGENTS.md` restructure

> [!IMPORTANT]
> Drafted on 2026-12-29 from the review of `AGENTS.md` against published guidance made that day, whose recommendations became five decisions for the operator. Decision 3 was answered on 2026-12-29 (A); decisions 1, 2, 4 and 5 are pending, and each brief is added here, answered, once the operator answers it. The quoted passages were read again on 2026-12-29.

- **Issue:** none (work outside a plan step)
- **Plan:** [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) ("Instructions live in `AGENTS.md`, a format most coding agents read"); improvement [I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)
- **Tier / estimate:** not a plan step / 5 to 7 hours for decision 3 (2 to 3 for the move, 3 to 4 for the reorder), with the other decisions' estimates added as they are answered
- **Status:** Draft
- **Dates:** started 2026-12-29; finished YYYY-MM-DD

## Goal

`AGENTS.md` holds only rules that every tool and every person can follow, in an order that puts the commands and the boundaries first, and the rules that only Claude Code can follow live where Claude Code's documentation places them.

## Context

- **Decisions:** [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) (instructions in `AGENTS.md`) and its Update of 2026-12-27, which kept the one-line `CLAUDE.md` for now and planned its deletion ([I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)); [ADR 1048](../../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md) (`AGENTS.md` and `CLAUDE.md` in every repository from Phase 1).
- **Depends on:** nothing. All five decisions edit `AGENTS.md`, so the build waits until all five are answered and is made in one change.

## Scope

- **In:** `AGENTS.md` and `CLAUDE.md` in `russetleaf-docs`: the order of `AGENTS.md`, the move of the rules only Claude Code can follow, and what each answered decision adds.
- **Out:** the `AGENTS.md` files of the code repositories, which link to this repository's rules rather than copy them ([Phase 2 step 1.1b spec](../phase-2/1.1b-agent-workspace.md)).

## Approach

The answers are recorded here and in the decision log as they come. Once decisions 1 to 5 are all answered, one branch builds them together: the reorder, the move of the Claude-only rules into `CLAUDE.md` under a `## Claude Code` heading below `@AGENTS.md`, and a check with `/context all` that both files load.

## Decisions

Decision 3 is answered; decisions 1, 2, 4 and 5 are pending.

### Decision 3 of 5: move the Claude-only session mechanics out of `AGENTS.md`, and reorder what is left

**Answered by the operator on 2026-12-29: A.** The rules only Claude Code can follow move to `CLAUDE.md`, below `@AGENTS.md`, under a `## Claude Code` heading, and `AGENTS.md` is reordered (commands; **Never**; **Ask the operator first**; **Always**). [I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list) and [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s Update of 2026-12-27 are rewritten to match: `CLAUDE.md` is kept, and no longer deleted (decision log, 2026-12-29). The move is built with decisions 1, 2, 4 and 5.

Source: the review of `AGENTS.md` against published guidance (2026-12-29), recommendations 4 and 5. Category 2: option A departs from the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) update of 2026-12-27 and improvement I1-56, and every option moves rules the operator set. Quotes read again on 2026-12-29.

**The problem:** `AGENTS.md` is read by every tool ([ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) chose it for that), but about a third of it can only be followed in Claude Code: pacing to the usage windows and the `Pace:` line, the usage stop and `CronCreate` resume, `agents-status.md` and the agent summaries, the **Open items** section, no background shell left running, the main session never blocking, decisions cascading, eight briefs kept ready, and not repeating a reply a hook sent back. A person or another agent cannot tell which parts apply to them. The order also works against the reader: the commands are the last section, the operator's five reserved decisions are the seventeenth bullet, and rule 15 cites a rule name ("Background capacity is kept full") that no longer exists. Two placements are possible for the Claude-only part: `CLAUDE.md` below `@AGENTS.md`, or a rules file under `.claude/rules/`; the update of [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) of 2026-12-27 and I1-56 plan to delete the one-line `CLAUDE.md` once every place Claude Code runs reads `AGENTS.md` itself.

**The standard:**

- Anthropic, [Claude Code memory documentation](https://code.claude.com/docs/en/memory): "Add any Claude-specific instructions below the import", with the example `@AGENTS.md` followed by a `## Claude Code` section; "**Size**: target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence."; "[Imports] help you organize a long file but don't reduce its context cost, because imported files load together with the CLAUDE.md that imports them."; "**Structure**: group related instructions under markdown headers and bullets. Organized sections are easier for Claude to follow than dense paragraphs."
- Anthropic, [Extend Claude Code](https://code.claude.com/docs/en/features-overview): `.claude/rules/` "Loads | [...] Every session, or when matching files are opened"; "**Rule of thumb:** Keep CLAUDE.md under 200 lines. If it's growing, move reference content to skills or split into [...] files." (the files under `.claude/rules/`); subagents load "CLAUDE.md and git status", and "an agent whose definition sets [`omitClaudeMd`] starts without the user, project, and local CLAUDE.md files."
- Anthropic, [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices): the file holds first "How to confirm work in this repo: the exact test, typecheck, and lint commands, and how to run a single test file".
- GitHub, [How to write a great agents.md: lessons from over 2,500 repositories](https://blog.github.com/ai-and-ml/github-copilot/how-to-write-a-great-agents-md-lessons-from-over-2500-repositories/): "Put relevant executable commands in an early section:" and "Set clear rules using always do, ask first, never do."; the six core areas: commands, testing, project structure, code style, Git workflow and boundaries.
- Agentic AI Foundation, [AGENTS.md](https://agents.md/): "a dedicated, predictable place to provide the context and instructions to help AI coding agents work on your project"; typical sections: project overview, build and test commands, code style guidelines, testing instructions, security considerations.
- OpenAI, [Codex: AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md): instruction files are combined up to "the limit defined by `project_doc_max_bytes` (32 KiB by default)", after which Codex stops adding files; "Raise `project_doc_max_bytes` or split large files across nested directories to keep critical guidance intact."
- [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md): "Instructions live in `AGENTS.md`, a format most coding agents read, so the choice of tool can change without rewriting them."; its update of 2026-12-27 says the one-line import file "stays in every repository for now" and "the files are deleted then" (by I1-56).

**Options:**

Every option reorders the remaining `AGENTS.md` as the review proposes: what the repo is and where the rules live; **Commands** (pre-commit, bats, the strict build, markdownlint through CI, `tools/plan_to_issues.py`); **Never** (each with the hook or setting that enforces it); **Ask the operator first** (the five reserved categories, merged with "a departure from a standard" and "ask when an instruction can be read two ways", and the brief form as one line); **Always** (branch and pull-request workflow, record decisions and deferred work, fix related gaps, security governance, document at once); standards and skills as one line each. One requirement per bullet, a reason as one clause with the decision-log date, no session state; the broken "Background capacity is kept full" reference fixed. Target about 200 lines of short bullets.

- **A: the Claude-only part in `CLAUDE.md`, below `@AGENTS.md`** (the review's recommendation 4 as written). What gets built: the move, the reorder, a `## Claude Code` section, and a check with `/context all` that both files load. Cost: 5 to 7 hours (2 to 3 for the move, 3 to 4 for the reorder); $0. Risk: low; the main session's context is the same, and `CLAUDE.md` is the documented place. Work later: I1-56 is rewritten, since `CLAUDE.md` then holds content and is no longer deleted. Departure: from the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) update of 2026-12-27 and I1-56 (delete the one-line `CLAUDE.md`).
- **B: the Claude-only part in `.claude/rules/claude-session.md`,** with no `paths:` frontmatter, so it loads in every Claude Code session; `CLAUDE.md` stays the one line `@AGENTS.md`. What gets built: as A, with the rules file instead of the `CLAUDE.md` section, and a check with `/context all` that the rules file loads in the main session and whether it loads in subagents. Cost: 5.5 to 7.5 hours; $0. Risk: low; the same context as A in the main session; whether rules files load in subagents is not stated on the pages read, so the check decides whether the read-only agents need `omitClaudeMd` or a note. Work later: none for I1-56. Departure: none from [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) or I1-56.
- **C: keep everything in `AGENTS.md`, only reordered,** with the Claude-only rules under a final `## Claude Code only` heading. Cost: 3 to 4 hours; $0. Risk: the file stays over Codex's 32 KiB unless decisions 1 and 2 bring it under; other tools still load rules they cannot follow. Work later: the split later if the file grows. Departure: none.

In A and B, the read-only agents (scanner, verifier, reviewer) get `omitClaudeMd` only where their own prompt already reads the files they need (the reviewer reads `AGENTS.md` explicitly); that is checked in the same change.

**Recommendation: A.** Anthropic's page names this exact placement ("Add any Claude-specific instructions below the import"); it keeps `AGENTS.md` portable and under Codex's 32 KiB budget just as B does.

**What changed (2026-12-29, after the operator's question):** B was recommended only to avoid reversing the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) update and I1-56. Their premise, deleting `CLAUDE.md` once Claude Code reads `AGENTS.md` itself, does not hold: Claude Code reads `CLAUDE.md`, which is why the one-line import exists. Whether rules files load in subagents is unknown, so it argues for neither option. With no technical reason left for B, the recommendation moves to A, and I1-56 and the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) note are rewritten in the same change.

## Tasks

- [x] Decision 3 answered and recorded in the decision log, with I1-56 and the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) note rewritten
- [ ] Decisions 1, 2, 4 and 5 answered and recorded here and in the decision log
- [ ] The reorder of `AGENTS.md` and the move of the Claude-only rules into `CLAUDE.md`, built in one change
- [ ] The read-only agents' `omitClaudeMd` checked, as decision 3 sets out

## Test

- `/context all` in a new Claude Code session shows both `CLAUDE.md` and `AGENTS.md` loaded; `pre-commit run --all-files` and `zensical build --strict` pass.
