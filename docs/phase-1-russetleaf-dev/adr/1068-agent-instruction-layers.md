# ADR 1068: Agent instruction layers and size budget

- **Status:** Accepted
- **Date:** 2026-12-29
- **Applies to:** both
- **Phase:** 1 (outside a plan step: the [`AGENTS.md` restructure](../../specs/phase-1/agents-md-restructure.md), decision 4). Every repository that calls the shared `doc-checks` workflow gets the size check, so later phases' repositories have it from their first commit.

## Context

[ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) puts the instructions for coding agents in `AGENTS.md`, a format most coding agents read. The rule for where a new rule goes, "Rules go in the repo, not only in an agent's memory", sent every rule the operator gave to `AGENTS.md` or to the standard it belongs to, and named no other layer. In practice almost every new rule went into `AGENTS.md`: 94 commits touch the file, 53 of them on 2026-12-27, 28 and 29, and it reached 68,662 bytes. Nothing measured its size; the first sign of growth was a model that missed a rule.

The tools that read the file set limits and give advice on what belongs in it:

- Codex combines instruction files up to "the limit defined by `project_doc_max_bytes` (32 KiB by default)", and stops adding files after it (OpenAI, "Codex: AGENTS.md"). The same page advises: "reserve formatting and lint checks for CI."
- Claude Code warns about a large file loaded at session start: "With a 200K context window, the warning starts at 40,000 characters per file." It advises: "**Size**: target under 200 lines per CLAUDE.md file. Longer files consume more context and reduce adherence." and "Keep it to facts Claude should hold in every session: build commands, conventions, project layout, "always do X" rules. If an entry is a multi-step procedure or only matters for one part of the codebase, move it to a [skill] or a [path-scoped rule] instead." (Anthropic, "How Claude remembers your project").
- Anthropic gives each layer its trigger: "Claude gets a convention or command wrong twice | Add it to [CLAUDE.md]", "You paste the same playbook or multi-step procedure into chat for the third time | Capture it as a [skill]", "You want something to happen every time without asking | Write a [hook]" (Anthropic, "Extend Claude Code"); and "keep the enforced set small. Every hook and deny rule will occasionally fire when it shouldn't, and someone has to maintain each one." (Anthropic, "Best practices for Claude Code").
- GitHub's sample prompt for repository instructions: "Instructions must be no longer than 2 pages." and "Instructions must not be task specific." (GitHub, "Adding repository custom instructions for GitHub Copilot").
- The `AGENTS.md` format's own page: "Treat AGENTS.md as living documentation.", with no size guidance (Agentic AI Foundation, "AGENTS.md").

No industry standard (NIST, ISO, CIS, OWASP) sets a size for agent instruction files; the figures above are the vendors' own.

## Decision

The operator answered decision 4 of the [`AGENTS.md` restructure](../../specs/phase-1/agents-md-restructure.md) with option A on 2026-12-29.

**A rule goes to the layer where it applies,** in the same session it is given, never only to an agent's memory, and the agent says where it put it:

| Layer | Where | A rule goes there when |
|---|---|---|
| `AGENTS.md` | the repository's root | every session of every tool needs it |
| A standard | `docs/standards/` (the [documentation style guide](../../standards/documentation.md), the [naming standard](../../standards/naming.md), the [bash script standard](../../standards/bash.md)) | it governs a kind of document, script or name |
| A skill | `.agents/skills/<name>/SKILL.md`, linked from `.claude/skills/<name>` (decision 2, the `handoff` skill) | it is a procedure used in some turns only |
| A hook, with one line in `AGENTS.md` | `tools/claude_*_hook.py` and pre-commit, the hook's docstring holding the detail | it must hold every time and a program can check it |
| The Claude-only file | `CLAUDE.md`, below `@AGENTS.md`, under `## Claude Code` (decision 3) | only Claude Code can follow it |
| An agent's memory | the tool's private memory | only the exceptions the rule lists (session state, one tool's chat habits, rules a program already enforces, personal matters, anything the operator says is for memory only), and never as the only place a rule exists |

The [agent setup README](../../agents/README.md) (decision 6), holds the layers, the size budget, the list of exceptions kept in memory (moved out of `AGENTS.md`) and the index of every rule with the layer it lives in.

**`AGENTS.md` has a budget of 24 KiB (24,576 bytes).** It leaves room under Codex's 32 KiB for nested `AGENTS.md` files and the user's own instructions, and keeps the file well under the 40,000 characters at which Claude Code warns. `tools/check_agents_size.py` prints the file's size and runs in pre-commit and in the shared `doc-checks` workflow, so all five working repositories get it. The check only warned until decisions 1 to 3 of the restructure brought the file under the budget; it now runs with `--fail`, so a file over the budget fails the check (decision log, 2026-12-30).

## Alternatives considered

- **Reword the rule only, with no check (decision 4, option B):** the size is checked by eye at the weekly review. The growth of 53 commits in three days happened under weekly reviews, so a review alone does not hold the budget.
- **The check only, with the rule unchanged (option C):** each new rule meets a failing check with no rule saying where it should go instead, so rules are cut or squeezed into longer sentences rather than moved.
- **A budget of 32 KiB, Codex's limit itself:** leaves no room for nested files or the user's own instructions, after which Codex silently stops adding files.

## Consequences

- New rules land where they apply, and a rule that no longer fits the budget moves to another layer rather than being dropped.
- The size is measured on every commit that touches `AGENTS.md` and in CI, rather than noticed when a model misses a rule.
- The check warned on every run until the restructure was built, since the file was about 67 KiB; since the restructure brought it to about 23 KB, a commit that takes it over the budget fails.
- A rule kept in a skill loads only when Claude Code or Codex matches the skill's description, so a turn may miss it; a rule that must hold every time goes to a hook instead.

## When to revisit

- A tool the project uses changes its limit (Codex's `project_doc_max_bytes`, Claude Code's warning) or its advice on instruction files.
- A rule that every session needs cannot fit the budget after the other layers have taken what they can.
- A new layer becomes available to every tool the project uses (for example, path-scoped rules that Codex also reads).

## References

- Agentic AI Foundation: ["AGENTS.md"](https://agents.md/), checked 2026-12-29
- Anthropic: ["Best practices for Claude Code"](https://code.claude.com/docs/en/best-practices), checked 2026-12-29
- Anthropic: ["Extend Claude Code"](https://code.claude.com/docs/en/features-overview), checked 2026-12-29
- Anthropic: ["How Claude remembers your project"](https://code.claude.com/docs/en/memory), checked 2026-12-29
- GitHub: ["Adding repository custom instructions for GitHub Copilot"](https://docs.github.com/en/copilot/how-tos/configure-custom-instructions/add-repository-instructions), checked 2026-12-29
- OpenAI: ["Codex: AGENTS.md"](https://learn.chatgpt.com/docs/agent-configuration/agents-md), checked 2026-12-29
