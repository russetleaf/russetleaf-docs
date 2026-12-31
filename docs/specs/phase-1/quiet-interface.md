# Spec: The quiet interface for the operator's session

> [!IMPORTANT]
> Drafted on 2026-12-31 from the research agent's proposal of the same day, whose four decisions the operator answered on 2026-12-31: decision 1 B, decision 2 B, decision 3 B and decision 4 A. The build raised a fifth decision, on the floor's escape on agent-only turns, which is pending the operator ([decision 5](#decision-5-of-5-the-floors-escape-on-agent-only-turns)); until it is answered, the hook accepts both escapes, so that no earlier rule is narrowed. Option D of that decision holds the merge of this branch until the answer instead. The reviewer's report on the branch raised a sixth, on the console test session's exemption from the coordinator's checks, which is pending the operator ([decision 6](#decision-6-of-6-the-console-test-sessions-exemption)); the exemption is built as described under [Contract with the console](#contract-with-the-console) and is not accepted.

- **Issue:** none (work outside a plan step)
- **Plan:** the [decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), rows of 2026-12-31 "Quiet interface, decision 1: B" to "Quiet interface, decision 3: B"
- **Tier / estimate:** not a plan step / about 11 to 13 agent hours (6 to 8 for the rule and hook changes, about 5 for the console), the agent's estimates in the proposal
- **Status:** In progress: the rule and hook changes are built on the branch `agent/quiet-interface-hooks`, waiting for the reviewer and the operator's merge (a production change); the console is built on the branch `agent/rl-console`; decisions 5 and 6 are pending the operator
- **Dates:** started 2026-12-31; finished YYYY-MM-DD

## Goal

The operator's Claude Code window shows a plain exchange: the operator writes, the agent replies, and anything that needs the operator is in the reply or in `open-items.md`. Background activity (agent notices, tool rows, hook bounces) moves out of the replies and into a console of `tmux` panes the operator reads when they choose.

## Context

- **Decisions:** the decision-log rows of 2026-12-28 on the **Open items** section ("Open items kept in a file; replies end with the next three actions") and on agent-only turns ("No reply on a turn started only by agents"), which decisions 2 and 3 change; the row of 2026-12-29 "A standing work scanner" and [improvement I1-161](../../phase-1-russetleaf-dev/improvements.md#the-list), which set the floor's escape that decision 5 is about.
- **Depends on:** Claude Code 2.1.145 or later, whose Stop and SubagentStop hooks receive `background_tasks` and `session_crons` ([hooks reference](https://code.claude.com/docs/en/hooks#stop-input)); the focus-view test T1, run with the operator on 2026-12-31 ([T1's result](#t1-the-focus-view-test)).

## Scope

- **In:** `CLAUDE.md` ("State files", "Replies to the operator"), `tools/claude_open_items_hook.py`, a new `tools/claude_tasks_hook.py`, the second status line in `tools/claude_usage.py`, `.claude/settings.json`, the [agent setup README](../../agents/README.md), and the console: `scripts/workstation/rl-console.sh` with its bats test, `tools/claude_console.py` and the `tmux` line in `scripts/workstation/setup-ubuntu.sh`.
- **Out:** a separate dispatcher session (decision 1, option C), which T1 showed is not needed, and a Claude Code mod (option D); the `MessageDisplay` hook, which T1 gave no cause to build, built only if agent-only turns are later seen to leave text with the rules alone.

## Approach

Decision 1 (B) quiets the one session by rules and hooks, and adds the console. The hooks write the running work to state files with no tool call by the agent: `tools/claude_tasks_hook.py` writes `background-tasks.json` and the **Running** section of `agents-status.md` at each stop. The open-items hook sends each reason back as one line, with the full text in `hook-reason.md`. Decision 2 (B) cuts the **Open items** section to one line except on a sitting's first reply and when what it shows changed. Decision 3 (B) leaves agent-only turns with no text, except a usage stop or a closed SSH connection. With decision 2, the operator added a fifth pane to the console that shows the full `open-items.md`, zoomed to the full window when wanted, so the console has two panes on top and three below. Decision 4 (A) names the launcher `scripts/workstation/rl-console.sh` and the session `rl-console`.

The agent's choices in the build, recorded in the decision log where the operator may overturn them: what starts a sitting (30 minutes of the operator's inactivity, or an "away" or "back" command), and the reverse waiting-run check (a run listed as waiting that the turn's lookup does not list is refused, failing open per repository). The hook trusts `background_tasks` for the agent count only when an entry's `type` is one of the documented agent types, since the values have not yet been seen in a real input; each stop writes a sample of the arrays' fields to `~/.local/state/russetleaf/stop-input-sample.json` so that they can be checked.

### Contract with the console

The console improvements of 2026-12-31 (improvements I1-237 to I1-239, the operator's order of that day) are built on two branches at once, so the hooks and the console agree on two names, fixed here:

- **`background-tasks.json`, version 2,** written by `tools/claude_tasks_hook.py` and read by pane 4 of the console (`tools/claude_console.py`). Each task in a session's `tasks` has `attention` (null, `"needs_you"` or `"error"`) and `attention_reason` (null or short text built by the hook from fixed words, the tool's name or the error type, never a command line or an agent's text, at most 80 characters). Each session has `recent`: for 60 minutes after its `ended_at`, each task that ended `failed` or `killed`, or with a `StopFailure` in the agent (`attention` `"error"`), and each agent that stopped while marked `"needs_you"` (with that reason). `ended_at` is the time the task was first seen ended, so a failed task that later lists still hold neither restarts its 60 minutes nor returns once they are over; each session's `ended_first` maps those IDs to that time, kept for 6 hours, and the console need not read it. A `StopFailure` inside a subagent is not documented (the [subagents page](https://code.claude.com/docs/en/sub-agents#api-errors-in-subagents) says only that a background subagent ended by an API error "is marked failed"), so that path is kept but unconfirmed. The console renders `attention` on a `recent` entry as on a task, so both values can appear there.
- **`RL_CONSOLE_TEST=1`,** set by `scripts/workstation/rl-console.sh --test` for the console's own Claude Code session, beside `CLAUDE_CODE_DISABLE_CRON=1`. In such a session `tools/claude_open_items_hook.py` keeps the copy and logging checks, the decision-brief form and the check of a reply line that answers a decision, and skips the coordinator's duties (Open items, the quiet agent-only turn, the idle-capacity count, the pace line and agent floor, the usage stop, the resume check and the waiting-approvals lookup), writing none of the coordinator's state, `hook-reason.md` included (a block carries its full text instead); `tools/claude_usage.py` adds no usage line before its prompts. Only the value `1` counts. **Pending the operator ([decision 6](#decision-6-of-6-the-console-test-sessions-exemption)):** nothing ties the variable to the launcher, so any session that sets it loses those checks.

The source of "needs you", the agent's choice, recorded here where the operator may overturn it: two hook inputs that carry the agent's `agent_id`, `PermissionRequest` (a permission prompt from a background subagent, which Claude Code surfaces in the main session; cleared at the agent's next tool call) and `PermissionDenied` (auto mode refused one of the agent's calls; kept until the agent stops). The `Notification` hook was not used: its `agent_needs_input` type is for separate background sessions, fires only while agent view is open, and names no agent. No marker file is written by an agent, since an agent does not know its own `agent_id`. An agent that stops for a decision or for a push that needs the SSH connection says so in its report, which reaches `open-items.md` and pane 5. A refusal by the guard hook or by a deny rule fires no `PermissionDenied`, so it is not marked. The module's docstring quotes the passages of the hooks reference and the subagents page this rests on.

### T1: the focus-view test

Run with the operator on 2026-12-31. With background agents running, Claude Code's focus view folded the agents' finish rows into one "Ran N agents" row and hid the "Message queued" rows inside a "Called 1 tool" row; no "Allowed by auto mode" row appeared, and each "Message from @…" row showed as one collapsed line. The window is therefore quiet enough with decision 1's option B, and the separate dispatcher session (decision 1, option C) is not needed.

## Decisions

Decisions 1 to 4 were answered by the operator on 2026-12-31: 1 B, 2 B, 3 B, 4 A. Their briefs are in the research agent's proposal and their answers in the decision log. Decision 5, raised by the build, and decision 6, raised by the reviewer's report on the branch, are pending the operator. Decision 6 was added after decisions 1 to 5 were written; their headings keep "of 5" so that links to them stay valid.

### Decision 1 of 5: how the operator's window is quieted

**Answered by the operator on 2026-12-31: B.** Settings and rule changes in the one session, plus the `tmux` console.

### Decision 2 of 5: the open items at the end of every reply

**Answered by the operator on 2026-12-31: B.** One line on every reply, `Open items: <n> decisions, <n> approvals waiting - next: <first item>`, with the link; the full section on a sitting's first reply and whenever the first three items, the waiting runs or the agent floor changed. The operator added with this answer ("2 = B plus a fifth pane") a fifth pane in the console that shows the full `open-items.md`, zoomed to the full window when wanted, so the console has two panes on top and three below.

### Decision 3 of 5: text on agent-only turns

**Answered by the operator on 2026-12-31: B.** No text on a turn started only by agents, except a usage stop or a closed SSH connection. This changes the wording of the 2026-12-28 rule ("no reply or one line"), as the operator accepted with the answer.

### Decision 4 of 5: names for the console launcher and its terminal session

**Answered by the operator on 2026-12-31: A.** `scripts/workstation/rl-console.sh` and the `tmux` session `rl-console`.

### Decision 5 of 5: the floor's escape on agent-only turns

**Pending the operator.** Interim build (option C) on the branch `agent/quiet-interface-hooks`, so that neither earlier rule is narrowed before the answer.

**The problem:** the floor of running agents applies on every turn, agent-only turns included, so that finished agents are replaced (decision log, 2026-12-29). Its one escape is a line in the reply, `No background work available:`, that names a scanner run less than 30 minutes old that found nothing ([I1-161](../../phase-1-russetleaf-dev/improvements.md#the-list)). Decision 3 leaves agent-only turns with no text, so the escape there cannot be written without breaking decision 3, and dropping it would narrow I1-161. The evidence behind the line is the scanner's saved list, `~/.local/state/russetleaf/independent-work.md`: its `Scanner run:` line and its empty **Independent work** table, which the hook already reads to check the line. The choice is which form the escape takes on an agent-only turn.

**The standard:**

- Google SRE book, [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): "Every page should be actionable.", "Every page response should require intelligence. If a page merely merits a robotic response, it shouldn't be a page." and "Pages should be about a novel problem or an event that hasn't been seen before." (read 2026-12-31).
- The project's own rule, improvement I1-161 ([improvements list](../../phase-1-russetleaf-dev/improvements.md#the-list)): "`tools/claude_open_items_hook.py` accepts a `No background work available:` line only when it names the **scanner** agent's latest run with its time and `~/.local/state/russetleaf/independent-work.md` from that run lists no independent work", done 2026-12-29: "the hook accepts the line only when its run, less than 30 minutes old, is the same date and minute as the `Scanner run:` line of `independent-work.md` and that file's **Independent work** table has no rows".
- The decision log, 2026-12-29, "A standing work scanner": the coding agent "writes a `No background work available:` line only when the scanner's latest run, named with its time, found nothing", and "the Stop hook's check of the scanner's run is [improvement I1-161](../../phase-1-russetleaf-dev/improvements.md)".
- No vendor guidance found on what a Stop hook should accept as proof that no work exists (searched: the Claude Code [hooks reference](https://code.claude.com/docs/en/hooks#stop-input), Stop input and decision control).
- No industry standard found that sets what an automated check should accept as proof that no work exists, or whether that proof is shown to a person. Searched, all read 2026-12-31:
    - NIST SP 800-53 Rev. 5, read from NIST's [OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json): SI-4, SI-4(5) and AU-5 govern alerts on compromise and on audit failures, not routine status. SI-4(5) reads "Alert [personnel or roles] when the following system-generated indications of compromise or potential compromise occur: [compromise indicators]." (the catalog's parameters in brackets). AU-5 reads "Alert [personnel or roles] within [time period] in the event of an audit logging process failure".
    - NIST SP 800-61 Rev. 3, [publication page](https://csrc.nist.gov/pubs/sp/800/61/r3/final): its abstract covers incident response within the Cybersecurity Framework 2.0, and the page says nothing on alert volume or on notices that need no action.
    - CIS Controls v8, [Control 8, Audit Log Management](https://www.cisecurity.org/controls/audit-log-management): "Collect, alert, review, and retain audit logs of events that could help detect, understand, or recover from an attack." The page says nothing on alert volume.
    - EEMUA 191 and ISA-18.2, through a secondary source only (the standards' own text was not read): Kim VanCamp, [Alarm Management by the Numbers](https://www.chemengonline.com/alarm-management-numbers/), Chemical Engineering, 2016. It says "EEMUA-191 defines the start of an alarm flood as a 10-minute period with more than 10 new alarms", and it describes nuisance alarms as "alarms that operators have come to expect, and in most cases, ignore or consider to be informational". Read with the SRE passage above, the no-work line on an agent-only turn is that kind of alarm. The quote does not settle what evidence the hook should accept.
- How comparable production systems handle it: Prometheus Alertmanager, [Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) (read 2026-12-31). "Inhibition is a concept of suppressing notifications for certain alerts if certain other alerts are already firing.", "Inhibitions are configured through the Alertmanager's configuration file." and "Silences are a straightforward way to simply mute alerts for a given time." In each, a machine checks recorded state, or a time limit, and suppresses the notice. No person writes text to justify it. The scanner's fresh, empty list plays that part here (option A). No other comparable system was found where an idle check needs text written to a person as proof that no work exists.

**Options:**

- **A: the scanner's list alone.** On an agent-only turn, the escape is the list's `Scanner run:` line less than 30 minutes old and no rows under **Independent work**; the `No background work available:` line is text, refused there like any other. Operator turns keep the line. What gets built: the line removed from the text an agent-only turn may hold, the docstring and tests. Cost: about 0.5 agent hours; $0. Risk: low; a missing list gives no escape, so the hook asks for a scanner run, which is the remedy anyway. Work later: none. Departure: from I1-161's form on agent-only turns (the escape is the list without the line); the evidence, a scanner run less than 30 minutes old that found nothing, is unchanged.
- **B: the I1-161 line as permitted text.** On an agent-only turn, the line is the only escape, as on operator turns, and the third text such a turn may hold beside a usage stop and a closed SSH connection. What gets built: the list-alone escape removed, the docstring and tests. Cost: about 0.5 agent hours; $0. Risk: low; the line appears in the operator's window each time the floor goes unmet with no work, which is the robotic response the SRE passage says should not be a page. Work later: none. Departure: from decision 3's "no text" (a third exception).
- **C: both (the interim build).** On an agent-only turn, either escape passes: the list alone, or the line as permitted text. The line counts only while the floor is unmet and it names a scanner run less than 30 minutes old that found nothing. A stale line, or one written while the floor is met, is sent back as text. What gets built: nothing more, since C is already built. Cost: none now; $0. Risk: low; two paths to check instead of one, and the line can still appear. Work later: none. Departure: from decision 3's "no text", in the same way as B, whenever the line is used. Merging the branch `agent/quiet-interface-hooks` before decision 5 is answered puts C in force.
- **D: hold the merge of the branch `agent/quiet-interface-hooks` until decision 5 is answered.** Nothing is merged, so C never comes into force. The branch is changed to the option chosen, A or B, and then merged. What gets built: A's or B's change on the branch, after the answer. Cost: the answer's own 0.5 agent hours; $0. Until then, the console's pane 4 (`background-tasks.json`, which `tools/claude_tasks_hook.py` writes), the one-line Open items, the quiet agent-only turns and the one-line hook reasons all wait. Risk: low; the old hooks and rules stay in force, with the noise decisions 1 to 3 set out to remove. Work later: rebasing the branch if `main` moves. Departure: none.

**Recommendation: A.** The evidence is the same list in every option, and the line adds nothing the hook does not already read; on an agent-only turn it is a robotic response, which the SRE passage says "shouldn't be a page", and decision 3 removed such text from those turns. A keeps I1-161's substance (a scanner run less than 30 minutes old that found nothing) and changes only its form where no text is written, while operator turns keep the line unchanged. It is also how Alertmanager's inhibition works: recorded state suppresses the notice. No industry standard decides the question. If the operator does not want C in force even for a short time, D holds the merge until the answer, at the cost of the waiting work named in D.

### Decision 6 of 6: the console test session's exemption

**Pending the operator.** Raised by the reviewer's report on head 79f6292f of the branch `agent/quiet-interface-hooks`, 2026-12-31. A security decision (a control that can be turned off), so the agent does not decide it; the exemption is built as described under [Contract with the console](#contract-with-the-console) and is not accepted.

**The problem:** the console's own Claude Code session (pane 1 of `rl-console`, started by `scripts/workstation/rl-console.sh --test`) runs no agents and schedules nothing, yet on its first run the open-items hook sent it the coordinator's demands. The build therefore skips the coordinator's checks in any session whose environment has `RL_CONSOLE_TEST=1`: the usage stop, the resume check, the agent floor and pace line, the Open items checks, the quiet agent-only turn and the waiting-approvals lookup, and `tools/claude_usage.py` drops its usage line. Nothing ties the variable to the launcher: set in any session, through an `env` block in a settings file, a `--settings` flag or the operator's shell, it turns those controls off there. The test session's real protection is the launcher's `--disallowedTools` and `CLAUDE_CODE_DISABLE_CRON=1`, which the hook cannot check. The launcher on the branch `agent/rl-console-lane1` already saves the session ID it starts pane 1 with, and whether the build used `--test`, to `~/.local/state/russetleaf/console-session`.

**The standard:**

- NIST SP 800-53 Rev. 5, read 2026-12-31 from NIST's [OSCAL catalog](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json) (the catalog's parameters in brackets): AC-6, "Employ the principle of least privilege, allowing only authorized accesses for users (or processes acting on behalf of users) that are necessary to accomplish assigned organizational tasks."; AC-6(1), "Authorize access for [individuals and roles] to: (a) [organization-defined security functions (deployed in hardware, software, and firmware)] ; and (b) [security-relevant information]."; CM-5, "Define, document, approve, and enforce physical and logical access restrictions associated with changes to the system."; SC-3, "Isolate security functions from nonsecurity functions."
- Claude Code [settings](https://code.claude.com/docs/en/settings): an `env` block "inside a settings file is an ordinary key and follows the levels above."; the [CLI reference](https://code.claude.com/docs/en/cli-reference): `--session-id` "Use a specific session ID for the conversation (must be a valid UUID)"; the [hooks reference](https://code.claude.com/docs/en/hooks#environment-variables-a-hook-inherits): "A hook process inherits the parent environment."; its [common input fields](https://code.claude.com/docs/en/hooks#common-input-fields) give `session_id`, "Current session identifier", and no field naming the session's disallowed tools. All read 2026-12-31.
- How comparable production systems handle it: none found in this session; the MITRE ATT&CK page for "Impair Defenses: Disable or Modify Tools" was searched, but the site refused the fetch.

**Options:**

- **A: keep the variable as built.** Cost: none; $0. Risk: medium; any session that sets the variable loses the usage stop, the resume check and the floor with no notice. Work later: none. Departure: from AC-6(1) and CM-5 (the exemption is not bound to its role), to be recorded as a controlled deviation if chosen.
- **B: keep it, tied to the launcher.** The hooks skip the checks only when the variable is `1`, the input's `session_id` equals the first line of `console-session` and its second line is `test=1`; otherwise every check runs and one line says the variable was ignored. Cost: about 1 agent hour; $0. Risk: low; an agent can still write the state file, as it can the hook, so this is defense in depth. Work later: none. Departure: none.
- **C: remove the exemption.** Cost: about 0.5 agent hours, and the launcher's variable removed on pull request #1128; $0. Risk: low for the controls; the test session is again sent the usage stop, the resume check's request for a `CronCreate` job it cannot make and the Open items section, once per turn. Work later: none. Departure: none.
- **D: keep the usage stop and the resume check in every session; skip only the Open items checks, the quiet agent-only turn and the floor.** Cost: about 0.5 agent hours; $0. Risk: low for the controls; the test session still gets the noise of C for those two checks. Work later: none. Departure: none.

**Recommendation: B.** It keeps the test session quiet while binding the exemption to the one session the launcher started with `--test`, as AC-6(1) and CM-5 ask, for about an hour, with the file the launcher already writes. It is defense in depth, as the guard hook is.

## Tasks

- [x] Rule and hook changes, decisions 1 to 3, on the branch `agent/quiet-interface-hooks` (prep agent).
- [x] The reviewer's findings on that branch, including the interim escape (option C of decision 5).
- [ ] The console, decisions 1, 2 and 4, on the branch `agent/rl-console` (prep agent): the launcher with its bats test, `tools/claude_console.py` with its tests, five panes (the fifth from decision 2), and the setup-script line.
- [ ] The reviewer's report on each branch.
- [x] T1, the focus-view test, with the operator, run on 2026-12-31: option C of decision 1 is not needed ([T1's result](#t1-the-focus-view-test)).
- [ ] Decision 5's answer built, recorded here and in the decision log.
- [x] I1-237's data: `background-tasks.json` version 2 with each agent's "needs you" and error states (prep agent, 2026-12-31).
- [ ] The console's test session (`RL_CONSOLE_TEST=1`) gets the safety checks only: built by the prep agent on 2026-12-31, pending the operator's answer to [decision 6](#decision-6-of-6-the-console-test-sessions-exemption), which may change or remove it.
- [ ] A copied block that only attaches to `tmux` or runs the console launcher passes without the logging wrapper, with rule 7 of the `handoff` skill naming it: built and tested in the prep agent's worktree on 2026-12-31, not yet committed. The commit was refused by the guard hook and auto mode, so it waits on the operator (see the agent's report).

## Acceptance criteria

- [ ] `python3 -m unittest discover -s tools/tests </dev/null` passes on each branch.
- [ ] On an agent-only turn, an empty reply passes once the floor is met or an escape stands; any other text, except a usage stop, a closed SSH connection or (until decision 5 is answered) the `No background work available:` line, is sent back. That line passes only while the floor is unmet and it names a scanner run less than 30 minutes old that found nothing.
- [ ] `scripts/workstation/rl-console.sh` builds the session `rl-console` with five panes, two on top and three below, and a second run attaches without changing it.

## Risks and rollback

- The documented values of `background_tasks` may differ from a real input; the hook falls back to the transcript when no entry has an agent type, and `stop-input-sample.json` shows the real values.
- Rollback: revert the pull requests; the earlier hook and rules return with them, and the state files they no longer write are left in place.

## Outcome

Filled in when the work is done.

- **Actual hours:** <hours> (estimate about 11 to 13).
- **What changed from this spec, and why.**
- **Follow-ups:** decision-log entries for decision 5 once answered.
