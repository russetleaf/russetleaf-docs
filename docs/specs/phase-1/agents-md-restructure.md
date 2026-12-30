# Spec: The `AGENTS.md` restructure

> [!IMPORTANT]
> Drafted on 2026-12-29 from the review of `AGENTS.md` against published guidance made that day, whose recommendations became five decisions for the operator. Decisions 2 (B) and 3 (A) were answered on 2026-12-29; decisions 1, 4 and 5 are pending, and each brief is added here, answered, once the operator answers it. The quoted passages were read again on 2026-12-29.

- **Issue:** none (work outside a plan step)
- **Plan:** [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) ("Instructions live in `AGENTS.md`, a format most coding agents read"); improvement [I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)
- **Tier / estimate:** not a plan step / 4.5 to 6.5 hours for decision 2, plus its trial, and 5 to 7 hours for decision 3 (2 to 3 for the move, 3 to 4 for the reorder), with the other decisions' estimates added as they are answered
- **Status:** Draft
- **Dates:** started 2026-12-29; finished YYYY-MM-DD

## Goal

`AGENTS.md` holds only rules that every tool and every person can follow, in an order that puts the commands and the boundaries first, and the rules that only Claude Code can follow live where Claude Code's documentation places them.

## Context

- **Decisions:** [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) (instructions in `AGENTS.md`) and its Update of 2026-12-27, which kept the one-line `CLAUDE.md` for now and planned its deletion ([I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)); [ADR 1048](../../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md) (`AGENTS.md` and `CLAUDE.md` in every repository from Phase 1).
- **Depends on:** nothing. All five decisions edit `AGENTS.md`, so the build waits until all five are answered and is made in one change.

## Scope

- **In:** `AGENTS.md` and `CLAUDE.md` in `russetleaf-docs`: the order of `AGENTS.md`, the move of the rules only Claude Code can follow, and what each answered decision adds; for decision 2, the `handoff` skill (`.agents/skills/handoff/SKILL.md` and the link `.claude/skills/handoff`) and the "Setup guides" section of the [documentation style guide](../../standards/documentation.md#setup-guides).
- **Out:** the `AGENTS.md` files of the code repositories, which link to this repository's rules rather than copy them ([Phase 2 step 1.1b spec](../phase-2/1.1b-agent-workspace.md)).

## Approach

The answers are recorded here and in the decision log as they come. Once decisions 1 to 5 are all answered, one branch builds them together: the reorder, the move of the Claude-only rules into `CLAUDE.md` under a `## Claude Code` heading below `@AGENTS.md`, and a check with `/context all` that both files load. The same branch builds decision 2: the shared hand-off rules merged into the style guide's "Setup guides" section, the chat protocol in the `handoff` skill, and a trial session that hands over a step and asks Claude Code `What skills are available?`.

## Decisions

Decisions 2 and 3 are answered; decisions 1, 4 and 5 are pending.

### Decision 2 of 5: move the hand-off procedure into a `handoff` skill, merged with the style guide's setup-guide rules

**Answered by the operator on 2026-12-29: B.** The chat protocol for hand-offs moves to `.agents/skills/handoff/SKILL.md`, the location Codex reads and the open agent skills standard's layout, with `.claude/skills/handoff` as a symbolic link to it for Claude Code. The [documentation style guide](../../standards/documentation.md#setup-guides)'s "Setup guides" section becomes the single source of every rule shared by guides and chat hand-offs, and takes the rules now only in `AGENTS.md`. A trial session checks that Claude Code lists the linked skill (`What skills are available?`); if it does not, the files go to `.claude/skills/handoff/` and the answer becomes option A. [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) gets an Update note for the exception (decision log, 2026-12-29). The move is built with decisions 1, 3, 4 and 5.

Source: the review of `AGENTS.md` against published guidance (2026-12-29), recommendation 3. Category 2: it moves rules the operator set in the decision log, and changes how [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s "instructions live in `AGENTS.md`" applies. Quotes read again on 2026-12-29.

**The problem:** the `### Hand-offs` section is 5,562 words, 52% of `AGENTS.md`. About 3,000 of those words are a procedure used only in turns that give the operator steps: written out in full, password prompts named, Bitwarden unlocked once, safe to paste with the `tee` logging wrapper and `direnv exec`, copied one step at a time with `wl-copy` and the `wl-paste -n | cmp -s` check, `ssh -T git@github.com` as the last line, readable in a terminal. Part of it is a near-verbatim copy of the [documentation style guide](../../standards/documentation.md#setup-guides)'s "Setup guides" section (console steps follow the screen, read-only checks first, Bitwarden item check, safe to paste, every block sets what it needs), so the same rule lives in two places, and the style guide's "The same standard in a chat session" points back to `AGENTS.md`. Every session and every subagent (scanner, verifier, reviewer, prep), which never hands steps to the operator, loads the whole procedure.

**The standard:**

- Anthropic, [Claude Code memory documentation](https://code.claude.com/docs/en/memory): "Keep it to facts Claude should hold in every session: build commands, conventions, project layout, "always do X" rules. If an entry is a multi-step procedure or only matters for one part of the codebase, move it to a [skill] or a [path-scoped rule] instead."
- Anthropic, [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices): "That kind of knowledge goes in a [skill]: a procedure or a piece of team knowledge saved at [...]" (a `SKILL.md` file in a folder under `.claude/skills/`) and "For a skill Claude can start on its own, it sees the name and description in every session, but only [reads the full file] when the task calls for it. A long release procedure sitting in a skill doesn't weigh on your unrelated bug fix the way it would in CLAUDE.md."
- Anthropic, [Extend Claude Code](https://code.claude.com/docs/en/features-overview): "**How Claude chooses skills:** Claude matches your task against skill descriptions to decide which are relevant. If descriptions are vague or overlap, Claude may load the wrong skill or miss one that would help."
- Anthropic, [Skills](https://code.claude.com/docs/en/skills): "Claude skipped a rule that must hold every time: move the rule into a [hook] [...]" and "After [compaction], Claude Code [can keep only the start of an invoked skill], so put the most important instructions near the top of `SKILL.md`." Project skills load from `.claude/skills/` "in the directory where you start it and in every parent directory up to the repository root"; the page does not mention `.agents/skills`.
- OpenAI, [Codex: build skills](https://learn.chatgpt.com/docs/build-skills): "For repositories, Codex scans `.agents/skills` in every directory from your current working directory up to the repository root." "Skills use progressive disclosure." "Skills build on the open agent skills standard".
- GitHub, [Adding repository custom instructions for GitHub Copilot](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions), sample prompt: "Instructions must not be task specific."
- How comparable repos handle it (review, GitHub API): `apache/airflow` keeps 13 skills in `.claude/skills/`; `vercel/next.js` keeps tool-neutral skills (`create-pr`, `backport-pr`, `deploy-release-test`) in `.agents/skills/`.
- [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md): "Instructions live in `AGENTS.md`, a format most coding agents read, so the choice of tool can change without rewriting them."

**Options:**

All three keep one line in `AGENTS.md` ("Steps for the operator follow the `handoff` skill and the style guide's setup-guide rules") and the Stop hook's output checks, which keep working whether or not the skill loads. In A and B the style guide's "Setup guides" section becomes the single source of every rule shared by guides and chat hand-offs; the rules now only in `AGENTS.md` (every password prompt named, Bitwarden unlocked once, `direnv exec` in logged blocks, filtering with `-no-color` and `2>&1`) move into it. The skill holds only the chat protocol (one step at a time, `wl-copy` and the `cmp` check, the `tee` wrapper, `next` and `check`, `ssh -T` last, terminal layout), opens by telling the agent to read the style guide's section, and has the description "Use whenever giving the operator steps, commands, a hand-off or a clipboard copy".

- **A: `.claude/skills/handoff/SKILL.md`.** What gets built: the skill, the style-guide additions, the `AGENTS.md` and style-guide pointers, and a trial session that hands over a step. Cost: 4 to 6 hours plus the trial; $0. Risk: medium; a skill loads when Claude matches its description, so a turn may miss it (mitigated by the description, the one line in `AGENTS.md` and the Stop hook); after compaction only its start may be kept (mitigated by putting the copy-and-check rules first). Work later: the same content again for another tool if the tool changes. Departure: from [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s reason for `AGENTS.md`: the chat protocol is readable by Claude Code only; also reverses the placement of the decision-log rows (2026-12-21 to 2026-12-29) that put the hand-off rules in `AGENTS.md`.
- **B: `.agents/skills/handoff/SKILL.md`, with `.claude/skills/handoff` as a symbolic link to it.** The same content as A in the location Codex reads (and the open agent skills standard's layout), with the link for Claude Code. What gets built: as A, plus the link and a check in the trial that Claude Code lists the linked skill (`What skills are available?`); if it does not, the files go to `.claude/skills/` and B becomes A. Cost: 4.5 to 6.5 hours plus the trial; $0. Risk: as A, plus the unconfirmed behavior of a linked skill folder, settled by the trial. Work later: none for a tool change. Departure: none from [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) (tool-neutral location); the same placement reversal as A.
- **C: keep the procedure in `AGENTS.md`, deduplicated.** Delete from `AGENTS.md` what the style guide already says, keep the chat protocol there, shortened to short bullets with one worked example. Cost: 2 to 3 hours; $0. Risk: low for adherence of this procedure, but every session and subagent still loads about 1,500 to 2,000 words it rarely needs, against Anthropic's "If an entry is a multi-step procedure [...] move it to a skill". Work later: none. Departure: none.

**Recommendation: B.** Anthropic's guidance puts a multi-step procedure in a skill that loads "when the task calls for it", and Codex reads the same skill from `.agents/skills`, so B removes about 3,000 words from every session while keeping [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md)'s tool neutrality, which A gives up; the Stop hook, which checks the output regardless, covers the medium risk that a turn misses the skill, and the trial settles the symbolic link before anything relies on it.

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
- [x] Decision 2 answered and recorded in the decision log, with the [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) Update note
- [ ] Decisions 1, 4 and 5 answered and recorded here and in the decision log
- [ ] The `handoff` skill and the style guide's merged "Setup guides" section, built with the same change, and the trial that Claude Code lists the linked skill (falling back to option A if it does not)
- [ ] The reorder of `AGENTS.md` and the move of the Claude-only rules into `CLAUDE.md`, built in one change
- [ ] The read-only agents' `omitClaudeMd` checked, as decision 3 sets out

## Test

- `/context all` in a new Claude Code session shows both `CLAUDE.md` and `AGENTS.md` loaded; `pre-commit run --all-files` and `zensical build --strict` pass.
