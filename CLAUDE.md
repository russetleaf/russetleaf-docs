@AGENTS.md

## Claude Code <!-- style: allow -->

These rules can be followed only in Claude Code, so they live here, below the import, rather than in `AGENTS.md` ([`AGENTS.md` restructure spec](docs/specs/phase-1/agents-md-restructure.md), decision 3: A). Where a hook enforces a rule, its module docstring and its tests in `tools/tests/` are the only description of what it checks, and every figure lives there ([agent setup README](docs/agents/README.md#hooks)). The state files named below live in `~/.local/state/russetleaf/`, outside the repo.

### Agents and waiting

- **Agents are limited by decisions, not by number:** any number of forks and subagents may run in parallel, as long as none makes a decision the operator reserves (decision log, 2026-12-01, 2026-12-28).
- **The main session never blocks:** it never runs a command that waits more than about 30 seconds in its own foreground; a CI wait, merge watch or long build goes to a background agent or a background command that notifies it (decision log, 2026-12-29).
- **No agent finishes with a background shell running:** tests run in the foreground with standard input from `/dev/null`, and any background shell an agent starts is stopped before it reports (decision log, 2026-12-28, 2026-12-29).
- **The operator never waits on work that does not need them:** recording answers, commits, pushes, pull requests, merges of non-production pull requests once the checks pass, verifier runs and research run in the background while the agent presents the next question; answers given in one sitting are recorded on one branch (decision log, 2026-12-27).
- **Decisions cascade:** the reply that records an answer starts all the background work it unblocks, and the agents continue until the next reserved decision, a hand-off or the cluster; work outside the plan is proposed first as a list of tasks (decision log, 2026-12-28).
- **Merges of production changes are refused:** a check in `tools/claude_guard_hook.py` that refuses `gh pr merge` on a pull request whose **Change** section is filled is pending the operator's review in [pull request #905](https://github.com/russetleaf/russetleaf-docs/pull/905), and is not in force until it merges; until then, the rule in `AGENTS.md` ("Never merge a production change") is the only control on the model's side (decision log, 2026-12-29).

### Pacing and usage

- **Background work is paced to the usage windows:** while work that needs neither the operator nor the cluster exists, the agent keeps the five-hour and seven-day usage close to the pacing target, starting a batch from the scanner's list when behind and none when ahead. Enforced for Claude Code by `tools/claude_open_items_hook.py` (see its docstring), with the figures from `tools/claude_usage.py` (decision log, 2026-12-29).
- **The scanner finds the work:** run it at the start of every session, after every batch of merges, and whenever the hook asks for it; write its list, with the time of the run in New York time, to `independent-work.md`. A `No background work available:` line names a scanner run less than 30 minutes old that found nothing (decision log, 2026-12-29; I1-161).
- **Work stops before a usage limit and resumes by itself:** when a window calls for the stop, stop every background agent (each commits and pushes, to `agent/wip/<task>` when its branch cannot fast-forward), push the resume point and schedule the restart one minute after the reset with a one-shot `CronCreate` job whose prompt is "Resume from ~/.local/state/russetleaf/resume.md: resume every agent stopped by the limit with SendMessage, then start background work to the pace". Enforced for Claude Code by `tools/claude_open_items_hook.py` and `tools/claude_usage.py` (see their docstrings; decision log, 2026-12-29).
- **The operator's commands:** "agents threshold <n>" (write `<n>` to `usage-threshold`), "stop agents" and "start agents" (decision log, 2026-12-28).
- **The moment a usage-limit notice arrives,** schedule the resume for one minute after the reset time the notice states, with the same one-shot `CronCreate` job; the job lives only in the session, so it is lost if the session or the workstation stops.
- **On resume,** resume each stopped agent before starting new ones, without waiting for the operator.
- **The workstation stays awake** while agents run: `tools/claude_agents_inhibit.py` (see its docstring; risk R36).

### State files

- **`resume.md`** is rewritten each time an agent starts or finishes: every agent with its worktree, branch and last commit, commits not yet pushed, pending decisions and next steps.
- **`agents-status.md`** lists the agents running, queued and finished, rewritten the same way; the operator watches it with `watch -n 5 cat ~/.local/state/russetleaf/agents-status.md` (decision log, 2026-12-28).
- **`open-items.md`** is the full list of open items: everything the agent has said it is going to do and has not finished, and every decision and hand-off waiting on the operator, never shortened or summarized, and an item leaves it only when it is done, with the reply that removes it saying so. It starts with a **Decisions** section ("None" when there are none) ranking decisions and hand-offs together: each item carries its estimate, the operator's minutes and the agent hours it unblocks (with the hand-off steps it unblocks), the same estimate going with it in the queue of briefs; items are ranked by agent hours unblocked per minute of the operator's time, the most hours in total first when runnable work would run out before the operator's next sitting, and the critical path breaks ties. Merge-ready pull requests are hand-offs on the same scale, handed over as one batched merge step (decision log, 2026-12-28, 2026-12-29).
- **Pushed to `russetleaf-agent-state`:** `resume.md` and `open-items.md` on every rewrite while the SSH connection is open, and each finished agent's report as `agents/<YYYY-MM-DD>/<HHMM>-<task>.md` (New York time); the files hold session state only, never a secret or account ID.

### Replies to the operator

- **Every reply ends with an Open items section:** the next three action items, which are the first three of `open-items.md`'s ranked **Decisions** list, in its order (or "1. None"), the line `Independent background work: <n running>`, a `Pace:` line, and the link [open-items.md](https://github.com/russetleaf/russetleaf-agent-state/blob/main/open-items.md); never a pointer to another reply. Enforced for Claude Code by `tools/claude_open_items_hook.py` (see its docstring; decision log, 2026-12-28).
- **Agent-only turns are quiet:** a turn started only by an agent's notification, hand-back or message gets no reply or one line, unless the operator's hands are needed now (a usage stop, a closed SSH connection); decisions an agent raises go to the decision log, the spec and `open-items.md` (decision log, 2026-12-28).
- **Hand-offs follow the [`handoff` skill](.agents/skills/handoff/SKILL.md);** the hook checks its copy, logging and next-reply rules (see its docstring).
- **Decision briefs follow the fixed form** in `AGENTS.md` ("Ask the operator first"); enforced for Claude Code by `tools/claude_open_items_hook.py`.
- **Briefs are kept ready:** at least the next eight ranked decision briefs are written out in full in the session's scratch folder; the reply that records an answer hands the recording to an agent and gives the next brief (decision log, 2026-12-29).
- **Work is never described as under way before it has started.**
- **A reply sent back by a hook is never repeated:** the next message adds only what the hook asks for, and the agent checks what the hook checks before replying (decision log, 2026-12-29).
- **"ssh open"** means the operator has opened the connection with `ssh -T git@github.com`: push without asking for a touch; if a push is still refused or waits, say the connection has closed.
