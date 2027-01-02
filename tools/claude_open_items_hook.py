#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code Stop hook: send a reply back if it breaks the reply and hand-off rules.

The rules live in CLAUDE.md ("Claude Code": "Pacing and usage", "Replies to the operator")
and in the hand-off skill, .agents/skills/handoff/SKILL.md ("Hand-off protocol": "Copy and
check", "Writing each step"); checked on every reply:

- **Open items:** the reply to the operator ends with an **Open items** section (decision
  log, 2026-12-18, 2026-12-28), which holds the next one to three action items for the
  operator, as numbered or bulleted top-level lines ("1. None" when there are none), the
  background line, the "Pace:" line and a line naming the full list's file, `open-items.md`
  (`~/.local/state/russetleaf/open-items.md`, or its page in `russetleaf-agent-state`), which
  holds every item the agent has said it is going to do and has not finished. The parts are
  checked in this order, and only the first one missing is reported: the heading, the
  background line, the line naming `open-items.md`, the count of action items (none, or more
  than three, is sent back), a pointer to another reply, the written count, then the "Pace:"
  line and the floor. Not checked: that the items are a numbered list rather than bullets,
  that the line naming the file is a Markdown link to its page in `russetleaf-agent-state`
  (any line naming `open-items.md` passes), and the order of the section's lines.
- **Agent-only turns are quiet:** on a turn with no operator message since the last reply
  (only a task notification or an agent's hand-back or message), the Open items section, the
  background line and its count are not asked for, and an empty or one-line reply passes;
  the other checks below still apply to whatever the reply says. Decisions an agent's result
  raises go to the decision log, the spec and open-items.md, and the next reply to the
  operator lists them (decision log, 2026-12-28). The turn's kind is read from the
  transcript's source fields; when they are missing or unknown, it is an operator turn.
- **Idle capacity:** that section carries the line "Independent background work: <n
  running>" (decision log, 2026-12-27 and 2026-12-28). The written count is checked against
  the session's transcript, which records each agent's launch and end: a count above the
  transcript's is refused. Claude Code's Stop input has no list of running agents, so the
  transcript is the only source. Each launch counts until the agent ends, and again after a
  resume (a SendMessage that resumes it). Only a recognized end lowers the count: a task
  notification with a final status (completed, failed, killed or stopped), its hand-back, a
  stop, or a task summary line giving it a status other than running; a notification or
  hand-back absorbed while a turn runs counts too, though it is recorded only as a
  queue-operation entry or a queued_command attachment (2026-12-30: two agents read as running
  for days without it); never an agent's
  message while it works. Left out of the count: scanner runs (by the agent's type, rl-agent-scanner) and
  watchers, merge waits and CI waits, by a launch description that starts with "Watch",
  "Wait", "Merge watch", "Merge wait", "CI watch" or "CI wait", in any form ("Watching",
  "Waits"); the same words elsewhere in a description ("Push and merge waiting branches")
  leave the agent counted. A change to the transcript's message formats can make the count
  wrong either way: an end no longer recognized reads high, which lets the floor pass with
  fewer agents than it asks for; a launch or resume no longer recognized reads low, which,
  with the floor, sends back every turn while the gap lasts. Reading low is the unsafe
  direction, so only a recognized end lowers the count, and the tests hold a sample of each
  format the hook reads.
- **Background work is paced to the usage windows:** that section also carries a line
  starting "Pace:", giving the seven-day usage against its target line, the five-hour usage
  against its ceiling, the agent floor and what was started. The floor comes from
  claude_usage.pace_plan(), the even-flow pacing on the weekly limit (brief 293, "Pacing: A"
  as amended, and "Presence: D", answered 2026-12-30; that module's docstring gives every
  figure): a target line from the week's start to 99.9% at the weekly reset, a budget per
  five-hour window of (100 - weekly used) / windows left, the measured exchange rate between
  the meters, and a proportional-integral step on the gap that sets the agent floor and
  ceiling, both 0 while the five-hour window is at its ceiling, or ahead of its own line
  with the week on or ahead of the target line (behind it, only the ceiling and the stops on
  readings limit the agents); the
  operator's presence (tools/claude_presence.py, read once per turn with this session's
  transcript) sets that ceiling. The status bar and the prompt line use the same function,
  so all three agree. When the floor is above 0, the substantive agents the transcript shows
  running must number at least the floor, which every message states.
  Below it, the reply is sent back with the plan, the floor, the count and the order to start
  the difference from ~/.local/state/russetleaf/independent-work.md or run the scanner; the
  message says to run the scanner first when that file is missing, older than 60 minutes or
  lists fewer queued tasks than the floor. The one escape is a line starting "No background
  work available:" that names the scanner and its run's time (HH:MM, New York), less than 30
  minutes before now, the same run as the "Scanner run:" line of independent-work.md, whose
  Independent work table has no rows (I1-161); a missing or unreadable list, or one without
  that line, never blocks the escape. The floor applies on agent-only turns too, where the escape line may
  stand anywhere in the reply and the one-line quiet reply passes once the floor is met; it
  never applies while a window calls for the stop. It replaces the floor of
  max(4, ceil(gap / 2)) against each window's elapsed share x 95%, which itself replaced the
  check that let any one launch or resume in the turn excuse any gap (decision log,
  2026-12-29 and 2026-12-30). Missing, unreadable or stale figures (saved more than 6 hours
  ago), a missing seven-day figure, and a transcript that cannot be read, never block, and a
  window whose reset has passed is left out.
- **The monthly budget review comes first:** the budgets are reviewed on the first working
  day of each month, and the review is always the first open item until it is done (the
  operator's rule, decision log, 2027-01-01; ADR 1072, decision 6). On an operator turn whose
  Open items section passes the checks above, from the month's first working day in New York
  time (tools/first_working_day.py: Monday to Friday, not an observed New Year's Day,
  Independence Day or Labor Day, the only federal holidays that fall in days 1 to 7) until
  ~/.local/state/russetleaf/budget-review-done holds that month as YYYY-MM, the first action
  item must hold the text "Monthly budget review (<Month YYYY>)" ("Monthly budget review
  (January 2027)", in any case), and so must the first list line of the Decisions section of
  ~/.local/state/russetleaf/open-items.md when that file has one; the reply is sent back
  naming which is missing, with the order to present the review first, never to lift the
  block: the agent writes the file (`rl-first-working-day --record-done`) only after the
  operator says in chat that the month's review is done, never on its own to clear the check
  (CLAUDE.md, "State files"). A month whose review was never recorded stops being due when the
  next month starts, before its first working day. Fail-safe: a missing module or any error in
  the check never blocks, and an unreadable open-items.md skips the file's part. Not checked:
  that the review was actually done when the file is written; an agent can write the file, as
  it can edit the hook.
- **The full list in its file:** the section is found by its last heading anywhere in the
  reply; only list lines may follow it; the only pointer allowed is to `open-items.md`: a
  line that points to another reply ("the rest", "as in my earlier reply") instead of
  naming the file is sent back (decision log, 2026-12-28). Whether the items
  are ranked (decisions first, by what they unblock) is not checked; the rule is in
  CLAUDE.md ("Claude Code", "State files").
- **The SSH connection:** a reply that asks for `ssh -T git@github.com` gives it as the
  last line of a code block, never only in prose (decision log, 2026-12-21).
- **Copied one step at a time:** a reply with a block for the operator to run (a ``` or
  ~~~ fence, in a blockquote or not, in bash, sh, shell, shell-session, zsh or console, or
  untagged; or an HTML `<pre>` block; with or without a **Step N** label), or a block
  ending in `ssh -T git@github.com`, is sent back unless the turn wrote a file whose
  content is that block's text (a Write call, or a `cat > <file> <<EOF` or
  `tee <file> <<EOF` here-document), copied it with `wl-copy [-n] < <file>`, and then
  checked the clipboard against the same file, unchanged, in exactly the plain form
  `wl-paste -n | cmp -s - <file> && echo <word>`, with no `||` on its line, so a failed
  check cannot be covered by a fallback. Only commands count, never words inside quotes
  or a grep pattern. When a reply lists several steps' blocks for review, the copy must
  match one of them (the hand-off skill copies the first step and lists the rest). The whole line
  before a block that is not to be run is "Example:", "Output:" or "Expected:", or ends
  with "(not to be run)"; a block in another language (text, python) is not checked. A
  reply that gives a step ends with the next reply written out (`Reply: ...`). (Decision
  log, 2026-12-29: a one-line `gh pr merge` block with no Step label passed uncopied.)
  Limits: the hook reads the turn's tool calls, not their results, so it cannot see
  whether the `cmp` check printed its word or failed; and it does not find indented code
  blocks (four spaces, no fence), which it cannot tell from the project's four-space
  nested list items.
- **Safe to paste:** every block to be run is one `{ <commands>; } 2>&1 | tee
  ~/.local/state/russetleaf/handoff/<name>.log` that encloses every command, optionally
  followed by `ssh -T git@github.com` as its last line. Unlogged, alone in their block:
  one prompting command (sudo, ssh-add, read, passwd, bw unlock or bw login, or
  `ssh -T git@github.com`) with no chain, or lines that each only set, export or clear a
  variable or change directory (cd, export, unset), with no chain, no prompt, no command
  substitution (`$(` or a backtick) and no pipe; `source` and `.` run a file, so they are
  not setters (decision log, 2026-12-29).
- **Decision briefs follow a fixed form:** a reply with a decision (a line starting
  "Decision", after an optional heading mark or bold, such as "**Decision 2 of 4: ...**",
  outside fenced blocks, which are left out so a skeleton or draft shown in a ```text fence
  is not a brief; each brief runs from its line to the next such line or the Open items
  heading, whichever comes first) has, after it, a passage quoted word for word with its URL, an "Options" part with options
  A and B, and the Recommendation part of the decision-brief skill's skeleton
  (.agents/skills/decision-brief/SKILL.md; decision log, 2026-12-27; the operator's order,
  2027-01-01, after two briefs in two days left the recommendation in a closing paragraph):
  (a) after the Options label, a line of its own that starts "Recommendation" (after an
  optional bullet, heading mark or bold) and names one option letter next, as in "###
  Recommendation: B, Thin wrapper", "**Recommendation:** B" or "- **Recommendation: Option
  A**", and no second option letter right after it ("Recommendation: A or B", "A/B", "A,
  B" are refused; "B, A thin wrapper" is not); the letter must be one of the options listed between the Options label and that
  line (a line starting with the letter and a colon, period, parenthesis or dash), when any
  are found; a recommendation inside a paragraph ("my recommendation is B") does not count;
  (b) after it, a "Why" label (a line starting "Why", then a colon or the line's end) with at
  least one bullet or numbered line between it and the "Why not" label; (c) a line starting
  "Why not" with, after it, a line for every listed option other than the chosen one,
  starting with that letter followed by a colon, comma, period, parenthesis, dash or bold
  ("- **B, Automatic sync:** ..."), or naming the letter in the label line itself ("**Why
  not B:** ..."). The reason names each missing part and points to the skill. Not checked:
  that each Why bullet is tied to a quoted standard or a fact, the optional "What changed"
  part. A reply with more than one such line is sent back as well, since AGENTS.md puts
  decisions one per reply, and the reason names each line; every brief in it is still
  checked. The check applies on agent-only turns too, and, like every check, is not repeated on a reply sent back (`stop_hook_active`).
- **The written next reply answers a decision only beside its brief:** when the last
  `Reply:` line answers a step's decision (a step number, then a colon and a letter A to E,
  such as `4.7: C` or `5.6 decision 6: A`), the reply has a heading containing "Decision"
  that names the same step, followed by a full brief (a quoted passage with its URL,
  Options A and B, and the Recommendation part above). Reply lines that answer nothing (`next`, `ssh
  open`, `reply-line rule: yes`) pass (decision log, 2026-12-28).
- **The stop on readings:** when ~/.local/state/russetleaf/usage.json, which the status line
  writes (tools/claude_usage.py), shows a window that calls for the stop
  (claude_usage.should_stop(), on the readings alone, never a projection: the five-hour
  window at 90 per cent, or 97 while catching up or away; the seven-day window at 99.5; the
  fixed threshold in usage-threshold when set), the reply is sent back, on every turn,
  agent-only turns included, with the order to stop every background agent, push the resume
  point and schedule the restart one minute after the later reset, or at the operator's
  known return when it falls less than 2.5 hours after that reset (claude_usage.restart_text();
  CLAUDE.md, "Work stops before a usage limit and resumes by itself"). In away mode this is
  the normal path for a window that fills. It is not sent back once a
  line starting "Agents stopped at threshold:" appears, in the reply or in the transcript
  since the window started, with no agent launched or resumed after it. Missing, unreadable
  or stale figures (saved more than 6 hours ago, or a window whose reset has passed) never
  block (decision log, 2026-12-29: overnight, turns started by agents' notices never see the
  UserPromptSubmit line, and a watch armed by hand is lost with the session).
- **Nothing ends with no way back:** a Claude Code session acts only on an event (an operator
  message, a background agent's, shell command's or monitor's notice, or a scheduled job), so
  on every turn, agent-only turns and empty replies included, the reply is sent back when the
  turn would end with nothing to wake the session in time (the operator's order, decision log,
  2026-12-30: at about 21:15 New York the pace held with the five-hour window ahead of its
  line, the session ended its turn with no agent running and nothing scheduled, and sat idle
  for about 55 minutes after the hold lifted at the 21:40 reset). The wake sources, read from
  the transcript (wake_sources()): (a) background agents running, scanners, watchers and waits
  included (running_agents()); (b) background shell commands running (the result "Command
  running in background with ID: <id>", with no task notification giving that ID a final
  status, queued or not, and no TaskStop of it); (c) monitors running (the result "Monitor
  started (task <id>, ...)", until its timeout after its start passes, from the result's
  timeoutMs or else the "expires in" of its text, never for a persistent one; or a notice says
  "[Monitor expired"; or a final status or TaskStop ends it); (d) resumes pending: a CronCreate
  job whose result succeeded (its job ID from the result), not cancelled by a CronDelete of
  that ID; a one-shot job until it fires (its fire time, the result's nextFireAt or else the
  next match of its five-field cron after its creation in New York time, has passed; a system
  entry scheduled_task_fire names its taskId; or a later scheduled turn carries its prompt); a
  recurring job while not cancelled and less than 30 days old (the expiry), at the next match
  of its cron after now; and the last ScheduleWakeup without stop true, at its entry's time
  plus delaySeconds clamped to 60 to 3600 seconds, until that time passes. The cron parser
  reads numbers, `*`, `*/n`, ranges and lists; on the spring-forward day a time in the skipped
  hour is read an hour later and the day's times are taken in order of the instant, and on the
  fall-back day a repeated time is its first. A cron it cannot read, or a job whose fire time
  cannot be known, counts as pending at an unknown time, which meets any deadline (failing
  toward not blocking). The check applies when the usage record is fresh and (a) to (c) are
  empty; it then requires a resume from (d) firing no later than a deadline: when no stop is
  due and the pace holds, 5 minutes after claude_usage.hold_lifts_at() (the seven-day reset
  when the week is used up; at the ceiling, the five-hour reset; ahead of the line, the moment
  the line comes within 5 points of the reading or the week falls behind its own line, capped
  at the reset; for those two, never later than the next presence change by the clock or 30
  minutes from now, since away, idle or catching up raises the ceiling and the line rises);
  when it does not hold, 30 minutes from now (the floor check already asks for agents; this
  covers the turn it could not send back twice); after a "No background work available:" line
  that passes the floor's escape (a fresh scanner run that found nothing), at least 60 minutes
  from now (a rescan), unless a stop is recorded. While a stop is due, the stop's own rule
  applies until its "Agents stopped at threshold:" line is recorded; after that, the deadline
  is 5 minutes after the restart time (claude_usage.restart_time()). Away mode is no
  exception. The reason names the deadline in New York time and gives the remedy: a one-shot
  CronCreate job at that minute (a minute earlier when it is :00 or :30), its cron, and the
  prompt "Pace check: resume from ~/.local/state/russetleaf/resume.md; resume any agent stopped
  by the limit with SendMessage, then start background work to the pace", or starting
  background agents now if the pace allows. Missing or stale usage figures, an unreadable
  transcript, a first reading of the transcript that runs out of its time (below) and any
  error never block. The gaps the check cannot close: the hook never blocks twice in a row
  (`stop_hook_active`), so a turn that ignores the first reason ends anyway, and the first
  block is the one that counts; and a transcript resumed by a new process (claude --resume)
  keeps the shells, monitors, agents and CronCreate jobs of the process before, which ended
  with it, so they read as running or pending and the check passes when it should not (it
  fails open; no restart marker in the transcript was found to tell the processes apart). Not
  checked: that the job's prompt is the one given, and that the session stays open (a job
  lives only in the session).
- **Runs waiting for a deployment approval are hand-offs:** on every turn with an operator
  message, the hook lists the GitHub Actions runs waiting for an approval (environments with
  required reviewers, such as `plan` and `apply` in russetleaf-infra) by running
  `~/.local/bin/rl-agent-gh run list --status waiting` in the main clone of each of the five
  repos under ~/GitHub/ (REPOS; rl-agent-gh takes the repository from the clone's directory),
  all at once, with one deadline of WAITING_TIMEOUT seconds for all of them, under the hook's
  own 10-second limit in .claude/settings.json. Each waiting run's ID (the number in its URL)
  must appear in the reply's Open items section (an action item, or a line starting "Waiting
  approvals:", which is not counted as an action item), and in the Decisions section of
  ~/.local/state/russetleaf/open-items.md when that file has one; the reply is sent back with
  each run's link and how long it has waited (from its creation time). The check runs even
  when the reply fails an earlier check, since the hook never blocks twice in a row. It is
  fail-safe: a clone that is missing is skipped, and rl-agent-gh not installed, a run that
  fails, exits non-zero or misses the deadline (it is sent SIGTERM, on which rl-agent-gh
  revokes its token), or output that is not a JSON list, never blocks; it adds a warning
  (Claude Code's `systemMessage`) naming the repo and the cause instead. Not checked: that the
  reply names how long a run has waited, and runs in repos outside the five (decision log,
  2026-12-30: apply run #42 in russetleaf-infra waited about 19 hours unreported and blocked
  the next apply through its concurrency group). The lookup runs at most once per operator
  message (the operator's answer "A as refined", 2026-12-30): its result (the runs with their
  creation times, and the warnings) is saved to ~/.local/state/russetleaf/waiting-runs.json
  (WAITING_CACHE) with a key made of the transcript's path and the operator prompt's entry
  (its uuid, or its timestamp when it has none), and a later Stop with the same key (a reply
  sent back and written again in the same turn, or a dispatcher "Pace check" tick, which is a
  scheduled meta entry and never an operator prompt) reuses the saved result, with each wait
  measured again from the run's creation time, instead of calling rl-agent-gh again. A Stop
  with no readable transcript, or no operator prompt in it, runs the lookup and saves nothing.
  A cache that cannot be read or written only costs a fresh lookup. Not guarded: an agent can
  write the cache, as it can edit the hook, so a forged cache could hide a run until the next
  operator message.

Reads the hook's JSON from stdin. The reply is `last_assistant_message` when Claude Code
gives it, otherwise the text Claude wrote after the operator's last prompt, read from the
session's transcript; the transcript also gives the tool calls Claude made in the turn,
and without it the copy check is skipped. When a rule is broken, the hook blocks the stop
with the reasons, which Claude Code passes back to Claude to fix the reply. It never
blocks twice in a row (`stop_hook_active`), so it cannot loop, and it lets the stop
through when it cannot read the reply.

How the transcript is read, so the hook stays within the 10 seconds .claude/settings.json gives
it (review of pull request #1120: on a 381 MB transcript it took 10.5 to 10.9 s, and a timeout
loses every check silently). The reply, the turn's tool calls, the turn's kind and the
operator prompt's key are read backward from the end of the file, back to the last prompt
(read_turn(), turn_inputs(), prompt_key()). The agents, the wake sources and the stop lines
share one forward pass (read_scan()), which parses only lines that hold one of its key words,
after skipping the line kinds that hold no message; it saves its state, with the byte offset
reached, to ~/.local/state/russetleaf/transcript-scans/ (one file per transcript), and the next
Stop reads only the lines appended since, once hashes of the file's first 64 KiB and of the
4 KiB before that offset show the prefix unchanged (otherwise, and when the saved state cannot
be read, it starts again). A first pass that runs SCAN_BUDGET seconds (4) saves the offset it
reached and gives no result, so the checks that need it let that stop through and the next
Stop goes on from there. The waiting-runs lookup runs in a thread started at the beginning, so
its wait overlaps with the reading. Measured on that transcript: 3.5 s for the first pass, 0.04
s for a later Stop, 5.0 s with a 5-second lookup (7.5 s on main before this check). Not guarded:
an agent can write the saved state, as it can edit the hook, so a forged state could show an
agent running until the transcript's prefix changes.

Configured in .claude/settings.json.
"""
import hashlib
import html
import json
import os
import re
import shlex
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta

try:
    import claude_usage as usage
except ImportError:  # The usage check fails open without its module.
    usage = None

try:
    import first_working_day
except ImportError:  # The budget review check fails open without its module.
    first_working_day = None

# The heading may be Markdown (## Open items), bold (**Open items**) or plain, with a colon.
HEADING = re.compile(r'^\s*(#{1,6}\s*)?(\*\*|__)?open items\b', re.IGNORECASE | re.MULTILINE)
# The next reply must be near the end: within this many characters. The Open items section
# is found by its last heading anywhere in the reply, never by a fixed tail.
TAIL = 4000
# After the last Open items heading, only the section may follow: list items, their indented
# continuation lines, blank lines, labels and sub-headings, the line naming the full list's
# file, and the written next reply.
LIST_LINE = re.compile(r'^(\s+\S|\s*([-*+]|\d+[.)])\s|\s*#{1,6}\s|\s*(\*\*|__)|\s*(none|reply:)|'
                       r'\s*independent background work:|\s*no background work available:|'
                       r'\s*next batch:|\s*pace:|\s*waiting approvals:|.*open-items\.md)', re.IGNORECASE)
# The full list's file, which the section must name (decision log, 2026-12-28).
FULL_LIST = re.compile(r'open-items\.md', re.IGNORECASE)
# An action item: a top-level numbered or bulleted line, other than the background, batch and
# no-work lines and the line naming the full list's file. At most three (2026-12-28).
ACTION_ITEM = re.compile(r'^([-*+]|\d+[.)])\s+(?!(\*\*|__)?\s*(independent background work:|'
                         r'next batch:|no background work available:|pace:|waiting approvals:))',
                         re.IGNORECASE)
MAX_ITEMS = 3
# Pointers to another reply that stand in for items; a line naming open-items.md, the full
# list's file, may point to it (decision log, 2026-12-28).
POINTER = re.compile(
    r'\bthe rest\b|\bas in my (earlier|last|previous|other)\b|\bsee the full list\b|'
    r'\bin the order of the full list\b|\bas listed in (the|my)\b|\bfull list in (the|my)\b|'
    r'\bsee (the|my) (earlier|last|previous) (reply|message|list)\b|\band so on\b|\betc\.',
    re.IGNORECASE)

SSH = 'ssh -T git@github.com'
SHELL_LANGS = {'bash', 'sh', 'shell', 'shell-session', 'zsh', 'console'}
PRE_OPEN = re.compile(r'^(?:[ \t]*>)*[ \t]*<pre\b[^>]*>', re.IGNORECASE)
# A fenced block the operator is to run: one in a shell language, or with no language at all
# (decision log, 2026-12-29: a one-line `gh pr merge` block with no Step label passed
# uncopied and unlogged). Fences are ``` or ~~~, inside a blockquote or not.
RUN_LANGS = SHELL_LANGS | {''}
FENCE_OPEN = re.compile(r'^(?P<quote>(?:[ \t]*>)*)(?P<indent>[ \t]*)(?P<fence>`{3,}|~{3,})(?P<info>.*)$')
# A block that is not for the operator to run: the whole line before it is one of the labels
# the hand-off skill names, "Example:", "Output:" or "Expected:" (bold or as a list item allowed), or
# ends with "(not to be run)". Anything else in a shell language, or untagged, is to be run.
EXAMPLE_LABEL = re.compile(r'(example|output|expected):|.*\(not to be run\):?', re.IGNORECASE)
# The tokens that end one simple shell command and start the next, and those that chain two.
SEPS = {';', '&&', '||', '|', '|&', '&', '(', ')', '{', ';;', 'then', 'do', 'else', '!'}
CHAINS = {';', '&&', '||', '|', '|&', '&'}
# The log the logging wrapper writes to: `{ <commands>; } 2>&1 | tee <LOG>`.
LOG = re.compile(r'~/\.local/state/russetleaf/handoff/[\w.-]+\.log')
# A command that prompts goes alone in its block, unlogged; so does a block whose every line
# only sets, exports or clears a variable or changes directory for later blocks (`source` and
# `.` run a file, so they are not setters).
PROMPTS = re.compile(r'^(sudo|ssh-add|read|passwd)\b|\bbw (unlock|login)\b|^ssh -T git@github\.com$')
SETTER = re.compile(r'^(cd|export|unset)(\s|$)')
# What a setter line may not hold: a command substitution or a pipe runs another command.
NOT_SETTER = re.compile(r'\$\(|`|\|')
STEP = re.compile(r'^\s*\*\*Step \d+[a-z]?\b', re.IGNORECASE | re.MULTILINE)
NEXT_REPLY = re.compile(r'^\s*(\*\*)?Reply:', re.IGNORECASE | re.MULTILINE)
BACKGROUND = re.compile(r'independent background work:', re.IGNORECASE)
# The count on that line, and the two lines that excuse a count under the floor.
BACKGROUND_COUNT = re.compile(r'independent background work:\s*(\*\*|__)?\s*(\d+)\b', re.IGNORECASE)
NO_WORK = re.compile(r'^\s*([-*]\s*)?(\*\*|__)?No background work available:', re.IGNORECASE | re.MULTILINE)
# What that line must name: the scanner, and the time of its latest run (2026-12-29).
SCANNER = re.compile(r'\bscanner', re.IGNORECASE)
CLOCK = re.compile(r'\b([01]?\d|2[0-3]):([0-5]\d)\b')
# The scanner list's first line, "Scanner run: <YYYY-MM-DD HH:MM> America/New_York" (I1-161).
SCANNER_RUN = re.compile(r'^\s*Scanner run:\s*(\d{4})-(\d{2})-(\d{2})\s+([01]?\d|2[0-3]):([0-5]\d)\b',
                         re.IGNORECASE | re.MULTILINE)
# The floor of running agents comes from claude_usage.pace_plan(); a scanner run named on the
# no-work line counts for 30 minutes (a clock up to 5 minutes ahead allowed); the scanner's
# list is stale after 60 minutes (decision log, 2026-12-29).
SCANNER_FRESH, CLOCK_SKEW = 30 * 60, 5 * 60
WORK_STALE = 60 * 60
WORK_LIST = '~/.local/state/russetleaf/independent-work.md'
# The scanner's list: the rows of the table under its "Independent work" label, up to the next
# label ("Merge-ready", "Blocked", "Not scanned").
WORK_SECTION = re.compile(r'^\s*(#{1,6}\s*|\*\*|__)?independent work\b', re.IGNORECASE)
NEXT_SECTION = re.compile(r'^\s*(#{1,6}\s*|\*\*|__)?(merge-ready|blocked|not scanned)\b', re.IGNORECASE)
TABLE_RULE = re.compile(r'^\s*\|[\s:|-]*-[\s:|-]*$')
# The Pace line. The pacing (even flow to 99.9% of the week at its reset; the agent floor from
# a proportional-integral step on the gap) comes from claude_usage (decision log, 2026-12-30).
PACE = re.compile(r'^\s*([-*]\s*)?(\*\*|__)?Pace:', re.IGNORECASE | re.MULTILINE)
# A decision put to the operator: "**Decision ...", "## Decision ...", "Decision 2 of 4" (never
# "Decisions", as in the Open items list's "Decisions waiting").
DECISION = re.compile(r'^\s*(#{1,6}\s*)?(\*\*|__)?Decision(?!s)\b', re.MULTILINE)
URL = re.compile(r'https?://\S+')
QUOTED = re.compile(r'"[^"\n]{15,}"|“[^”]{15,}”|^\s*>\s*\S', re.MULTILINE)
OPTIONS = re.compile(r'^\s*([-*]\s*|\d+\.\s*)?(#{1,6}\s*)?(\*\*|__)?Options\b', re.MULTILINE | re.IGNORECASE)
# The brief's Recommendation part (the decision-brief skill, .agents/skills/decision-brief/SKILL.md):
# a heading or bold label of its own that names one option letter ("### Recommendation: B, Thin",
# "**Recommendation:** B", "- **Recommendation: A**"), never a sentence in a paragraph; then a
# "Why" label with a bullet after it, and a "Why not" label with a line for every other option.
RECOMMENDATION = re.compile(r'^[ \t]*([-*][ \t]+)?(#{1,6}[ \t]+)?(\*\*|__)?[Rr]ecommendation[ \t]*'
                            r'(\*\*|__)?[ \t]*[:—–-]?[ \t]*(\*\*|__)?[ \t]*(Option[ \t]+)?([A-E])\b'
                            r'(?![ \t]*(\*\*|__)?[ \t]*(or|and|/|&|\+|,)[ \t]*(Option[ \t]+)?[A-E]\b(?![ \t]+[a-z]))',
                            re.MULTILINE)
WHY = re.compile(r'^[ \t]*([-*][ \t]+)?(#{1,6}[ \t]+)?(\*\*|__)?Why(?![ \t]+not\b)[ \t]*(\*\*|__)?'
                 r'[ \t]*(:|$)', re.MULTILINE)
WHY_NOT = re.compile(r'^[ \t]*([-*][ \t]+)?(#{1,6}[ \t]+)?(\*\*|__)?Why not\b[^\n]*', re.MULTILINE)
BULLET = re.compile(r'^[ \t]*([-*+]|\d+\.)[ \t]+\S', re.MULTILINE)
LETTERS = 'ABCDE'
TEMPLATE = '.agents/skills/decision-brief/SKILL.md'
# A written next reply that answers a step's decision: "4.7: C", "**5.6 decision 6: A**".
REPLY_ANSWER = re.compile(r'\b(\d+\.\d+)\b[^:\n]*:\s*(\*\*|__|`)?([A-E])\b')
# A heading or bold line that contains "Decision" ("**Decision 1 of 1: 4.7 ...**",
# "## Step 4.7, decision 11"); never "Decisions".
DECISION_HEADING = re.compile(r'^\s*(#{1,6}\s+|\*\*|__)[^\n]*\bDecision\b[^\n]*$',
                              re.IGNORECASE | re.MULTILINE)


def option_label(letter):
    """A line that starts an option: "- **A:**", "**A (recommended):**", "Option A", "A."."""
    return re.compile(r'^\s*([-*]\s*|\d+\.\s*)?(\*\*|__)?(Option\s+)?' + letter + r'\b\s*[:.)(—–-]',
                      re.MULTILINE)


OPTION_A, OPTION_B = option_label('A'), option_label('B')
OPTION_LABELS = {letter: option_label(letter) for letter in LETTERS}


def names_option(letter):
    """A line in the Why not part that starts with an option's letter: "- **B, Thin:** ...",
    "- B (thin): ...", "Option C: ..."."""
    return re.compile(r'^[ \t]*([-*+][ \t]+|\d+\.[ \t]+)?(\*\*|__)?(Option[ \t]+)?' + letter +
                      r'[ \t]*[:.,)(—–*-]', re.MULTILINE)

RULE_OPEN = (
    'CLAUDE.md ("Every reply ends with an Open items section"): every reply ends with '
    'an "Open items" section holding the next three action items for the operator, as numbered '
    'or bulleted lines (decisions first, ranked by what they unblock, then hand-offs; "1. None" '
    'when there are none), the line "Independent background work: <n running>", a "Pace:" line '
    'giving the seven-day usage against its target line, the five-hour usage against its '
    'ceiling, the agent floor and what was started, and the path or '
    'link to the full list, '
    '~/.local/state/russetleaf/open-items.md, which holds every item and is rewritten whenever '
    'one is added, changed or done.'
)
REASON = 'The reply does not end with its Open items section. ' + RULE_OPEN + ' Add it now, as the end of the reply.'
FULL_LIST_REASON = (
    'The Open items section has no line naming the full list\'s file, open-items.md. ' + RULE_OPEN +
    ' Rewrite the file if it is out of date, and add the line, for example "Full list: '
    '`~/.local/state/russetleaf/open-items.md`".'
)
ITEMS_REASON = (
    'The Open items section has {count} action items; it holds one to three, as numbered or '
    'bulleted lines. ' + RULE_OPEN + ' Keep the next three in order (decisions first), "1. None" '
    'when there are none, and leave the rest to the file.'
)
POINTER_REASON = (
    'The Open items section points to another reply instead of the full list\'s file ("the '
    'rest", "as in my earlier reply" or similar). ' + RULE_OPEN + ' The only pointer allowed is '
    'to open-items.md, and the file itself is complete; an item leaves it only when it is done, '
    'and the reply that removes it says so.'
)
BACKGROUND_REASON = (
    'The Open items section has no "Independent background work: <n running>" line. '
    'CLAUDE.md ("Background work is paced to the usage windows"): count the '
    'substantive background agents running (scanner runs, watchers and waits do not count) and write the '
    'line in the Open items section.'
)
RULE = (
    'CLAUDE.md ("Background work is paced to the usage windows"): "while work that needs '
    'neither the operator nor the cluster exists, the agent keeps the agents\' usage on an even '
    'flow toward the weekly limit at its reset, with room kept in the five-hour window for the '
    'operator, starting agents from the scanner\'s list up to the floor the hook states and '
    'none at its ceiling." The target line runs from the week\'s start to 99.9% at the weekly '
    'reset, and the agent floor comes from a proportional-integral step on the gap, 0 while '
    'the five-hour window is at its ceiling, or ahead of its own line while the week is on or '
    'ahead of the target line (tools/claude_usage.py\'s '
    'docstring).'
)
COUNT_REASON = (
    'The "Independent background work:" line has no number of agents running. Write the '
    'count, as "Independent background work: <n> running", counting substantive agents only.'
)
OVERSTATED_REASON = (
    'The reply says {written} background agents are running, but the session\'s transcript '
    'shows {real} (launched and not yet finished, stopped or handed back). Write the real count.'
)
PACE_LINE_REASON = (
    'The Open items section has no "Pace:" line. ' + RULE + ' Every reply to the operator has '
    'a "Pace:" line giving the seven-day usage against its target line, the five-hour usage '
    'against its ceiling, the agent floor and what was started, for example "Pace: seven-day '
    '30% used against a 45% line, five-hour 40% (ceiling 75%); floor 6; started 3 agents".'
)
FLOOR_REASON = (
    'Usage is behind the pace: {figures}. The proportional-integral step on the gap sets a '
    'floor of {floor} substantive agents running (ceiling {top}), and the transcript shows '
    '{count}. ' + RULE +
    ' In this turn, start {need} agents from ' + WORK_LIST + ' or run the scanner.{scanner} '
    'Update the count and the Pace line when writing to the operator. The only escape is a line '
    'starting "No background work available:" that names the scanner and its run\'s time (New '
    'York), a run less than 30 minutes old that found nothing: the run of the "Scanner run:" line '
    'in ' + WORK_LIST + ', with no rows under Independent work.'
)
SCANNER_FIRST = (
    ' The scanner\'s list {state}: run the scanner first (the scanner agent, reading every queue, '
    'derived work included), write its list to ' + WORK_LIST + ', then start the agents from it.'
)

SSH_REASON = (
    'The reply mentions `ssh -T git@github.com` but no code block ends with it. The handoff '
    'skill ("Copy and check"): when your next action needs the SSH '
    'connection, `ssh -T git@github.com` is the last line of the step\'s copied block, or '
    'a block of its own, shown and copied with wl-copy; never ask for it in prose. Copy it '
    'now and show the block. If the reply only discusses the rule and asks for nothing, '
    'say so in one line.'
)
COPY_REASON = (
    'The reply gives commands for the operator to run (a bash, sh, shell, shell-session, zsh, '
    'console, untagged or <pre> block), but this turn did not write that block\'s exact text to '
    'a file, copy that file with `wl-copy -n < <file>`, and then check the clipboard against the '
    'same file in the plain form `wl-paste -n | cmp -s - <file> && echo copied`, with no `||` '
    'fallback. The handoff skill '
    '("Copy and check"): every step with commands is copied in the reply '
    'that gives it, and "the copy is checked, never assumed". Write the block\'s '
    'exact text to a file with the Write tool (or a `cat > <file> <<\'EOF\'` here-document), '
    'copy it (`wl-copy -n < <file> >/dev/null 2>&1`, a literal path), check it with '
    '`wl-paste -n | cmp -s - <file> && echo copied`, and say it is on the clipboard. A block '
    'that is not to be run is written as a text block, or the whole line before it is '
    '"Example:", "Output:" or "Expected:", or ends with "(not to be run)".'
)
WRAP_REASON = (
    'A block for the operator to run is not wrapped as a whole in the logging wrapper: {first}. '
    'The handoff skill ("Copy and check"): "Every copied block that does not prompt is '
    'logged". Wrap every command of the '
    'block in one `{{ <commands>; }} 2>&1 | tee ~/.local/state/russetleaf/handoff/<name>.log`, '
    'so the operator replies `next` without pasting; only `ssh -T git@github.com` may follow '
    'the wrapper, as the block\'s last line. One command that prompts (sudo, ssh-add, read, '
    'passwd, bw unlock, bw login), with no `&&`, `;` or pipe, goes alone in its block, '
    'unlogged, as do lines that each only set, export or clear a variable or change directory '
    '(cd, export, unset), with no `$(`, backtick or pipe. Copy the corrected block again and '
    'check the copy.'
)
DECISION_REASON = (
    'The reply puts a decision to the operator that is not in the fixed form. AGENTS.md '
    '("Decision briefs", under "Ask the operator first"): '
    'each decision is its own brief with the problem; the standard, quoted word for word '
    'with its URL and read in this session; options labelled A and B (and C), each with '
    'what gets built, its cost, its risk, the work left for later and any departure; and a '
    'recommendation tied to the standard, as a heading of its own naming one option, with '
    '"**Why:**" bullets and "**Why not the others:**" lines. Missing: {missing}. Rewrite the '
    'brief from the skeleton in ' + TEMPLATE + ' (the decision-brief skill); if the '
    'point has only one sensible answer, state it as the plan instead of asking.'
)
ONE_PER_REPLY_REASON = (
    'The reply puts more than one decision to the operator: {lines}. AGENTS.md ("Decision '
    'briefs"): "Decisions are put one per reply, in the order the work needs them, each '
    'answerable on its own." Keep the first decision the work needs in this reply, and move '
    'the others to the ready briefs for later replies.'
)
ANSWER_REASON = (
    'The reply written out at the end ("{line}") answers decision {step}, but this reply does '
    'not contain that decision\'s full brief. The handoff skill ("Copy and '
    'check"): the reply written out may answer a decision only when the same message contains '
    'that decision\'s full brief; otherwise it names something that needs no decision, such '
    'as `next`, `ssh open` or a request for the next brief. {found} Either give the brief '
    'in this reply, under a heading containing "Decision" that names step {step}, with the '
    'standard quoted word for word with its URL, Options A and B, and a Recommendation heading '
    'with its Why and Why not the others parts (' + TEMPLATE + '); or '
    'change the reply line to one that answers nothing, such as a request for the brief.'
)
NEXT_REASON = (
    'The reply gives a step but does not end with the next reply written out. The handoff '
    'skill ("Copy and check"): every message ends with that next reply '
    'written out (for example "Reply: **next**"), after the Open items section.'
)
USAGE_REASON = (
    'Claude usage calls for the stop in the {windows} window ({basis}; {figures}). '
    'CLAUDE.md ("Work stops before a usage limit and resumes by itself"): stop every background '
    'agent now (each commits and pushes its work, to a wip/ branch when its own cannot take a '
    'fast-forward, and reports its next steps), rewrite and push the resume point '
    '(~/.local/state/russetleaf/resume.md and open-items.md, to russetleaf-agent-state), and '
    'schedule the restart {restart} with a one-shot CronCreate job. Then end the reply with a '
    'line starting "Agents stopped at threshold:" that names the agents stopped and the restart '
    'time; this check passes once that line is written, until an agent is launched or resumed.'
)
# The line that records the stop; a launch or resume after it voids it.
STOPPED = re.compile(r'^\s*([-*]\s*)?(\*\*|__)?Agents stopped at threshold:', re.IGNORECASE | re.MULTILINE)


def is_prompt(entry):
    """True for the operator's own prompt; tool results also arrive as user entries."""
    if entry.get('type') != 'user':
        return False
    content = (entry.get('message') or {}).get('content')
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return any(isinstance(b, dict) and b.get('type') == 'text' for b in content)
    return False


# What the session's transcript records about background agents. Claude Code's Stop input has
# no list of running agents (its fields are the common ones, stop_hook_active and
# last_assistant_message), so the count is rebuilt from the transcript: an agent is running
# from its launch ("Async agent launched" / "Fork started", with its agentId) until it ends:
# a task-notification giving it a final status (completed, failed, killed or stopped), its
# hand-back (an agent-message marked "[Subagent hand-back]"), a stop by TaskStop, or a summary
# line giving it a status other than running; a SendMessage that resumes it makes it running
# again. An agent's message while it works is no end: since the floor sends back every turn
# while too few agents run, reading low is the unsafe direction (review of #677). Only
# substantive agents count: a scanner run (its type) and a watcher, a merge wait or a CI wait
# (a description that starts with "Watch", "Wait", "Merge watch", "Merge wait", "CI watch" or
# "CI wait", in any of their forms) find or wait for work rather than doing it, so the Agent
# call that launched them leaves them out. A wait or watch word elsewhere in a description
# ("Push and merge waiting branches") does not: matching it there read low (review of #677).
# Watchers and timers that are shell tasks have no agentId.
AGENT_LAUNCH = re.compile(r'agentId: (a[0-9a-f]{8,})')
AGENT_NOTE = re.compile(r'<task-id>(\w+)</task-id>.*?<status>(\w+)</status>', re.DOTALL)
AGENT_ENDS = {'completed', 'failed', 'killed', 'stopped'}
AGENT_HANDBACK = re.compile(r'agent-message from="(\w+)">\s*\[Subagent hand-back\]')
AGENT_STOPPED = re.compile(r'Successfully stopped task: (\w+)')
AGENT_SUMMARY = re.compile(r'Task (a\w+) \(type: local_agent\) \(status: (\w+)\)')
AGENT_RESUMED = re.compile(r'"resumedAgentId":\s*"(\w+)"')
AGENT_KEYS = ('agentId', 'task-notification', 'stopped task', 'resumedAgentId', 'agent-message',
              'local_agent', 'subagent_type')
NOT_SUBSTANTIVE_TYPES = {'rl-agent-scanner'}
NOT_SUBSTANTIVE = re.compile(r'\s*(?:(?:merge|ci)\s+)?(?:watch(?:er|es|ing)?|wait(?:s|ing)?)\b',
                             re.IGNORECASE)


def entry_texts(content):
    """The text in a transcript entry's content: text blocks and tool results' text."""
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get('type') == 'text':
                yield block.get('text') or ''
            elif block.get('type') == 'tool_result':
                yield from entry_texts(block.get('content'))


def substantive(call):
    """False for an Agent call that launches a scanner, a watcher or a wait."""
    kind = str(call.get('subagent_type') or '')
    return kind not in NOT_SUBSTANTIVE_TYPES \
        and not NOT_SUBSTANTIVE.match(str(call.get('description') or ''))


def agent_calls(content):
    """The Agent tool calls in an assistant entry's content, by tool_use id."""
    if not isinstance(content, list):
        return {}
    return {block.get('id'): block.get('input') or {} for block in content
            if isinstance(block, dict) and block.get('type') == 'tool_use'
            and isinstance(block.get('input'), dict) and 'subagent_type' in block['input']}


def result_ids(content):
    """(text, tool_use_id) for each text in an entry's content; the id is None outside tool
    results."""
    if not isinstance(content, list):
        return [(text, None) for text in entry_texts(content)]
    found = []
    for block in content:
        if isinstance(block, dict) and block.get('type') == 'tool_result':
            found += [(text, block.get('tool_use_id')) for text in entry_texts(block.get('content'))]
        else:
            found += [(text, None) for text in entry_texts([block])]
    return found


def queued_texts(entry):
    """The text of a notice queued for the session: a queue-operation entry's content, or a
    queued_command attachment's prompt. A notice absorbed while a turn runs ("reason":
    "absorbed_mid_turn") is recorded only there, never as a user entry, so an end read only from
    user entries is missed (found on 2026-12-30: two agents and nine background commands read as
    running for days)."""
    if entry.get('type') == 'queue-operation' and isinstance(entry.get('content'), str):
        return [entry['content']]
    attachment = entry.get('attachment')
    if entry.get('type') == 'attachment' and isinstance(attachment, dict) \
            and attachment.get('type') == 'queued_command' and isinstance(attachment.get('prompt'), str):
        return [attachment['prompt']]
    return []


def ended_tasks(text):
    """The task IDs a text ends: a task notification with a final status, an agent's hand-back,
    or a stop by TaskStop."""
    ended = [task for task, status in AGENT_NOTE.findall(text) if status in AGENT_ENDS] if '<status>' in text else []
    if 'hand-back' in text:
        ended += AGENT_HANDBACK.findall(text)
    if 'stopped task' in text:
        ended += AGENT_STOPPED.findall(text)
    return ended


def running_agents(path, every=False):
    """The substantive agents' agentIds the transcript shows running, or None when it cannot
    be read; with every, scanners, watchers and waits too (each one's end wakes the session)."""
    state = scan(path)
    if state is None:
        return None
    return {agent for agent, alive in state['running'].items()
            if alive and (every or agent not in state['minor'])}


# Reading a large transcript is the hook's main cost: one of 381 MB took about 2.4 s a pass, and
# the hook has 10 seconds in all, up to 6 of them for the waiting-runs lookup. So the readers
# that need the whole history (the agents, the wake sources and the stop lines) share one
# forward pass, read as bytes, parsing only the lines that hold one of SCAN_KEYS (or the ID of a
# pending ScheduleWakeup call, for its result), after skipping the line kinds that never hold a
# message, a tool result or a queued notice (NOISE). The pass is incremental: its state is saved
# with the byte offset it reached (SCAN_DIR, one file per transcript), and the next Stop reads
# only the lines appended since, once hashes of the file's first 64 KiB and of the 4 KiB before
# the offset show the prefix unchanged; otherwise, and when the saved state cannot be read, it
# starts again from the first line. In one Stop the result is kept in memory per transcript
# state (path, size, modification time). A line not yet ended by a newline waits for the next
# Stop. The readers that need only the last turn (read_turn(), turn_inputs(), prompt_key())
# read backward from the end of the file.
NOISE = (b'{"type":"file-history-snapshot"', b'{"type":"data-flow-records"', b'{"type":"api-request',
         b'{"type":"pr-link"', b'{"type":"last-prompt"')
SCAN_KEYS = tuple(key.encode() for key in AGENT_KEYS + (
    '"Cron', 'Scheduled one-shot task', 'Scheduled recurring job', 'Cancelled job', '"ScheduleWakeup"',
    'Monitor', 'Command running in background', 'scheduled', 'Agents stopped at threshold'))
SCAN_VERSION = 1
SCAN_DIR = 'transcript-scans'
SCAN_HEAD, SCAN_TAIL = 64 * 1024, 4 * 1024
SCAN_MEMO = {}
# A pass that has run SCAN_BUDGET seconds (checked every SCAN_CHECK lines) saves the offset it
# reached and gives no result, so the hook lets the stop through this once and the next Stop
# goes on from there: the first pass over a large transcript never takes the hook past its
# 10 seconds.
SCAN_BUDGET, SCAN_CHECK = 4.0, 2000


def fresh_scan():
    """The state of a scan that has read nothing."""
    return {'offset': 0, 'running': {}, 'minor': set(), 'agent_calls': {}, 'calls': {}, 'call_ids': set(),
            'shells': {}, 'monitors': {}, 'jobs': {}, 'deleted': set(), 'fired': set(), 'wake': None,
            'stops': []}


SCAN_SETS = ('minor', 'call_ids', 'deleted', 'fired')


def scan_file(path):
    """The saved scan's file for a transcript: ~/.local/state/russetleaf/transcript-scans/<hash>.json."""
    return state_path(os.path.join(SCAN_DIR, hashlib.sha256(path.encode()).hexdigest()[:32] + '.json'))


def prefix_marks(f, offset):
    """Hashes of the file's first 64 KiB (or less, before offset) and of the 4 KiB before offset."""
    f.seek(0)
    head = hashlib.sha256(f.read(min(SCAN_HEAD, offset))).hexdigest()
    f.seek(max(0, offset - SCAN_TAIL))
    tail = hashlib.sha256(f.read(offset - max(0, offset - SCAN_TAIL))).hexdigest()
    return head, tail


def load_scan(path, f, size):
    """The saved scan for this transcript when its prefix is unchanged, else a fresh one."""
    try:
        with open(scan_file(path), encoding='utf-8') as saved_file:
            saved = json.load(saved_file)
        if not isinstance(saved, dict) or saved.get('version') != SCAN_VERSION or saved.get('path') != path:
            return fresh_scan()
        state, offset = saved['state'], saved['state']['offset']
        if not isinstance(offset, int) or not 0 < offset <= size \
                or list(prefix_marks(f, offset)) != saved.get('marks'):
            return fresh_scan()
        for name in SCAN_SETS:
            state[name] = set(state[name])
        return state
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return fresh_scan()


def save_scan(path, f, state):
    """Save the scan's state with the offset it reached; a failure only costs a full pass later."""
    try:
        data = {'version': SCAN_VERSION, 'path': path, 'marks': list(prefix_marks(f, state['offset'])),
                'state': dict(state, **{name: sorted(state[name]) for name in SCAN_SETS})}
        target = scan_file(path)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        temp = f'{target}.{os.getpid()}.tmp'
        with open(temp, 'w', encoding='utf-8') as out:
            json.dump(data, out)
        os.replace(temp, target)
    except (OSError, ValueError, TypeError):
        pass


def scan(path):
    """The shared reading of the transcript (read_scan()), or None when it cannot be read."""
    try:
        info = os.stat(path)
    except OSError:
        return None
    key = (path, info.st_size, info.st_mtime_ns)
    if key not in SCAN_MEMO:
        SCAN_MEMO.clear()
        SCAN_MEMO[key] = read_scan(path)
    return SCAN_MEMO[key]


def read_scan(path):
    """The forward pass over the transcript, from the saved offset, or None when it cannot be
    read: the agents (running: agentId to whether it still runs; minor: scanners, watchers and
    waits), the raw wake sources (wake_sources() reads them) and the stop lines since the last
    launch (stop_recorded() reads them)."""
    try:
        with open(path, 'rb') as f:
            size = os.fstat(f.fileno()).st_size
            state = load_scan(path, f, size)
            start = state['offset']
            f.seek(start)
            pos, began, complete = start, time.monotonic(), True
            for count, line in enumerate(f, 1):
                if not line.endswith(b'\n'):
                    break  # still being written; read at the next Stop
                if count % SCAN_CHECK == 0 and time.monotonic() - began > SCAN_BUDGET:
                    complete = False
                    break
                pos += len(line)
                if line.startswith(NOISE) or (not any(key in line for key in SCAN_KEYS)
                                              and not wanted_call(line, state)):
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                agents_entry(entry, state)
                wake_entry(entry, state)
                stop_entry(entry, state)
            state['offset'] = pos
            if pos != start:
                save_scan(path, f, state)
    except OSError:
        return None
    return state if complete else None


def wanted_call(line, state):
    """True when the line holds the ID of a pending ScheduleWakeup call, whose result text has no
    fixed words to look for."""
    return any(call.encode() in line for call in state['call_ids'])


def agents_entry(entry, state):
    """Read one transcript entry for the agents' launches, ends and resumes."""
    running, minor, calls = state['running'], state['minor'], state['agent_calls']
    for text in queued_texts(entry):
        for agent in ended_tasks(text):
            if agent in running:
                running[agent] = False
    content = (entry.get('message') or {}).get('content')
    if entry.get('type') == 'assistant':
        # Only what substantive() reads is kept, until the launch's result.
        calls.update({call: {'subagent_type': args.get('subagent_type'), 'description': args.get('description')}
                      for call, args in agent_calls(content).items()})
        return
    for text, call_id in result_ids(content):
        if 'Async agent launched' in text or 'Fork started' in text:
            for agent in AGENT_LAUNCH.findall(text):
                running[agent] = True
                if call_id in calls and not substantive(calls[call_id]):
                    minor.add(agent)
            calls.pop(call_id, None)
        for agent in ended_tasks(text):
            if agent in running:
                running[agent] = False
        for agent, status in AGENT_SUMMARY.findall(text) if 'local_agent' in text else []:
            if agent in running and status != 'running':
                running[agent] = False
        for agent in AGENT_RESUMED.findall(text) if 'resumedAgentId' in text else []:
            if agent in running:
                running[agent] = True


# Which input started the turn (decision log, 2026-12-28: a reply on every finished agent made
# the operator scroll hundreds of lines). Claude Code records each user entry's source:
# `origin.kind` is "human" for the operator's typed, queued or accepted prompts,
# "task-notification" for a background task's notice and "peer" for an agent's hand-back or
# message, and `turnOrigin` ("human", "task_notification", "peer") names what started the turn.
# Tool results, Stop hook feedback, usage-limit notices and system reminders (`isMeta`, no
# origin) are no input of their own. A reply ends with an assistant entry whose stop_reason is
# end_turn; the turn is every input since the last such reply. It is an agent turn only when
# every one of its inputs is shown to come from a notice or an agent; anything else, or a
# transcript that cannot be read, is an operator turn, so a change to these formats makes the
# hook ask for the Open items section rather than skip it.
AGENT_ORIGINS = {'task-notification', 'peer'}
AGENT_TURN_ORIGINS = {'task_notification', 'peer'}
AGENT_PREFIX = re.compile(r'\s*<(task-notification|agent-message)\b')
REPLY_ENDS = {'end_turn', 'stop_sequence'}


def input_kind(entry):
    """'operator' or 'agent' for an entry that is input to the turn, otherwise None."""
    if not is_prompt(entry):
        return None
    origin = entry.get('origin')
    kind = origin.get('kind') if isinstance(origin, dict) else None
    if kind == 'human':
        return 'operator'
    if kind in AGENT_ORIGINS:
        return 'agent'
    if kind is not None:
        return 'operator'
    if entry.get('turnOrigin') in AGENT_TURN_ORIGINS:
        return 'agent'
    if any(AGENT_PREFIX.match(text) for text in entry_texts((entry.get('message') or {}).get('content'))):
        return 'agent'
    if entry.get('isMeta') is True:
        return None
    return 'operator'


def reverse_lines(path, block=1 << 20):
    """The transcript's non-empty lines as bytes, last first, read in blocks from the end, so a
    reader that needs only the last turn never reads the rest. Raises OSError when the file
    cannot be read."""
    with open(path, 'rb') as f:
        f.seek(0, os.SEEK_END)
        pos, rest = f.tell(), b''
        while pos > 0:
            size = min(block, pos)
            pos -= size
            f.seek(pos)
            lines = (f.read(size) + rest).split(b'\n')
            rest = lines[0]
            for line in reversed(lines[1:]):
                if line.strip():
                    yield line
        if rest.strip():
            yield rest


def entries_backward(path):
    """The transcript's entries (dicts), last first; the line kinds in NOISE and lines that are
    not JSON are skipped. Raises OSError when the file cannot be read."""
    for line in reverse_lines(path):
        if line.startswith(NOISE):
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            yield entry


def turn_inputs(path):
    """The kinds of input since the last reply ended, or None when the transcript cannot be read.

    Read backward: the inputs after the last reply that ended, or, when none came after it, the
    inputs before it, back to the reply that ended before them (a reply ends the turn; the next
    input starts a new one)."""
    inputs = []
    try:
        for entry in entries_backward(path):
            if entry.get('type') == 'assistant':
                if inputs and (entry.get('message') or {}).get('stop_reason') in REPLY_ENDS:
                    break
                continue
            kind = input_kind(entry)
            if kind is not None:
                inputs.append(kind)
    except OSError:
        return None
    return inputs[::-1]


def agent_turn(path):
    """True only when every input since the last reply came from a notice or an agent."""
    inputs = turn_inputs(path) if path else None
    return bool(inputs) and all(kind == 'agent' for kind in inputs)


def read_turn(path):
    """(text, calls): what Claude wrote and called after the operator's last prompt.

    text is None when there is none; calls is None when the transcript cannot be read,
    otherwise each tool call's input as JSON text. Read backward to the last prompt."""
    groups = []
    try:
        for entry in entries_backward(path):
            if is_prompt(entry):
                break
            if entry.get('type') != 'assistant':
                continue
            texts, calls = [], []
            for block in (entry.get('message') or {}).get('content') or []:
                if not isinstance(block, dict):
                    continue
                if block.get('type') == 'text':
                    texts.append(block.get('text') or '')
                elif block.get('type') == 'tool_use':
                    calls.append(json.dumps(block.get('input') or {}))
            groups.append((texts, calls))
    except OSError:
        return None, None
    texts = [text for group in reversed(groups) for text in group[0]]
    calls = [call for group in reversed(groups) for call in group[1]]
    return ('\n'.join(texts) if texts else None), calls


def reply_from_transcript(path):
    """The text Claude wrote after the operator's last prompt, or None."""
    return read_turn(path)[0]


def open_items(reply):
    """The Open items section, from its last heading to the end, or None.

    None when there is no heading, or when prose follows the list (the list does not end the
    reply)."""
    headings = list(HEADING.finditer(reply))
    if not headings:
        return None
    # The pattern's leading \s* can start the match on an earlier blank line; the list
    # starts on the line that holds the heading's words.
    section = reply[reply.rfind('\n', 0, headings[-1].end()) + 1:]
    for line in section.splitlines()[1:]:
        if line.strip() and not LIST_LINE.match(line):
            return None
    return section


def has_open_items(reply):
    return open_items(reply) is not None


def has_background_line(reply):
    section = open_items(reply)
    return bool(section and BACKGROUND.search(section))


def has_full_list_line(reply):
    section = open_items(reply)
    return bool(section and FULL_LIST.search(section))


def action_items(reply):
    """The section's action items: top-level list lines other than the status lines."""
    section = open_items(reply) or ''
    return [line for line in section.splitlines()[1:]
            if ACTION_ITEM.match(line) and not FULL_LIST.search(line)]


def has_pointer(reply):
    """True when a line of the section, other than one naming open-items.md, is a pointer."""
    section = open_items(reply) or ''
    return any(POINTER.search(line) for line in section.splitlines()
               if not FULL_LIST.search(line))


def count_problems(reply, real=None):
    """The reason the background count line is wrong, if any.

    real is the set of agents the transcript shows running, or None when it is unknown; a
    written count above it is refused."""
    tail = open_items(reply) or reply[-TAIL:]
    found = BACKGROUND_COUNT.search(tail)
    if not found:
        return [COUNT_REASON]
    count = int(found.group(2))
    if real is not None and count > len(real):
        return [OVERSTATED_REASON.format(written=count, real=len(real))]
    return []


def presence_now(now, path):
    """The operator's presence (claude_usage.current_presence()), present without the module."""
    if usage is None:
        return None
    return usage.current_presence(now, path or None)


def scanner_line(text, now):
    """True when the text has a "No background work available:" line that names the scanner
    and its run's time (HH:MM, New York), less than 30 minutes before now."""
    found = NO_WORK.search(text)
    if not found:
        return False
    line = text[found.start():]
    end = line.find('\n', 1)
    line = line if end < 0 else line[:end]
    clock = CLOCK.search(line)
    if not (SCANNER.search(line) and clock):
        return False
    here = datetime.fromtimestamp(now, usage.NEW_YORK) if usage is not None else datetime.fromtimestamp(now)
    run = here.replace(hour=int(clock.group(1)), minute=int(clock.group(2)), second=0, microsecond=0)
    if (run - here).total_seconds() > CLOCK_SKEW:
        run -= timedelta(days=1)
    if not -CLOCK_SKEW <= (here - run).total_seconds() < SCANNER_FRESH:
        return False
    return list_agrees(run)


def work_list_path():
    """The scanner's saved list, ~/.local/state/russetleaf/independent-work.md."""
    return os.path.join(str(usage.STATE_DIR), 'independent-work.md') if usage is not None \
        else os.path.expanduser(WORK_LIST)


def list_agrees(run):
    """True unless the scanner's saved list contradicts the no-work line (I1-161): its
    "Scanner run:" time is not the run the line names, or its Independent work table has
    rows. A missing or unreadable list, or one without a "Scanner run:" line, never blocks."""
    try:
        with open(work_list_path(), encoding='utf-8') as handle:
            text = handle.read()
    except (OSError, ValueError):
        return True
    found = SCANNER_RUN.search(text)
    if not found:
        return True
    saved = run.replace(year=int(found.group(1)), month=int(found.group(2)), day=int(found.group(3)),
                        hour=int(found.group(4)), minute=int(found.group(5)))
    if saved != run:
        return False
    return not queued_tasks(work_list_path())


def queued_tasks(path):
    """The rows of the scanner list's Independent work table, or None when it cannot be read."""
    try:
        with open(path, encoding='utf-8') as handle:
            lines = handle.read().splitlines()
    except OSError:
        return None
    rows, inside = [], False
    for line in lines:
        if WORK_SECTION.match(line):
            inside = True
        elif inside and NEXT_SECTION.match(line):
            break
        elif inside and line.lstrip().startswith('|') and not TABLE_RULE.match(line):
            rows.append(line)
    return max(0, len(rows) - 1)  # the first row is the header


def scanner_state(floor, now):
    """Why the scanner must run first, or '' when its list is fresh and long enough."""
    path = work_list_path()
    try:
        age = now - os.path.getmtime(path)
    except OSError:
        return SCANNER_FIRST.format(state='is missing')
    if age > WORK_STALE:
        return SCANNER_FIRST.format(state=f'is older than 60 minutes ({age / 60:.0f} minutes)')
    queued = queued_tasks(path) or 0
    if queued < floor:
        return SCANNER_FIRST.format(state=f'has {queued} queued tasks, fewer than the floor of {floor}')
    return ''


def usage_record(now):
    """The saved usage record when it is readable and fresh, otherwise None."""
    if usage is None:
        return None
    try:
        record = usage.load()
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    if not isinstance(record, dict):
        return None
    saved = record.get('saved_at')
    if not isinstance(saved, (int, float)) or now - saved > usage.STALE_AFTER:
        return None
    return record


def stop_due(record, now, presence=None):
    """True when a window calls for the stop (claude_usage.should_stop()): no floor then."""
    try:
        return bool(usage.should_stop(record, usage.load_history(), now, usage.threshold_override(), presence))
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def floor_problems(text, path, now, presence=None):
    """The reason the running agents are fewer than the floor, if any. text is where the
    escape line may stand (the Open items section, or the whole reply on an agent-only turn).
    Missing, unreadable or stale figures, an unreadable transcript and a due stop never block."""
    record = usage_record(now)
    if record is None or stop_due(record, now, presence):
        return []
    try:
        plan = usage.pace_plan(record, usage.load_history(), now, presence)
    except (OSError, ValueError, TypeError, AttributeError, KeyError, ZeroDivisionError):
        return []
    if not plan or plan['agents_floor'] <= 0:
        return []
    running = running_agents(path) if path else None
    if running is None:
        return []
    floor = plan['agents_floor']
    if len(running) >= floor or scanner_line(text, now):
        return []
    return [FLOOR_REASON.format(figures=usage.plan_text(plan), floor=floor, top=plan['agents_ceiling'],
                                count=len(running), need=floor - len(running),
                                scanner=scanner_state(floor, now))]


def pace_problems(reply, path, now, presence=None):
    """The reasons the reply breaks the pacing rule: no Pace line, or fewer agents running than
    the floor (floor_problems)."""
    section = open_items(reply) or ''
    if not PACE.search(section):
        return [PACE_LINE_REASON]
    return floor_problems(section, path, now, presence)


def unquote(line, depth, indent):
    """The line with depth blockquote markers and up to indent spaces of indentation removed."""
    for _ in range(depth):
        line = re.sub(r'^[ \t]*> ?', '', line, count=1)
    return re.sub(r'^ {0,%d}' % indent, '', line) if indent else line


def fenced_blocks(reply):
    """[(language, text, first, last, label)] for each fenced block in the reply: ``` or ~~~,
    in a blockquote or not; the language is '' when untagged; the text has the quote markers
    and the fence's indentation removed; first and last are its fence lines' numbers (last is
    the line count for a fence never closed); label is the last non-blank line before it.
    An HTML <pre> block counts as an untagged block, its <code> tags removed and its
    entities decoded."""
    lines = reply.split('\n')
    blocks, i = [], 0
    while i < len(lines):
        pre = PRE_OPEN.match(lines[i])
        if pre:
            j = i
            while j < len(lines) and '</pre>' not in lines[j][pre.end() if j == i else 0:].lower():
                j += 1
            depth = lines[i][:lines[i].lower().index('<pre')].count('>')
            raw = '\n'.join(unquote(line, depth, 0) for line in lines[i:j + 1])
            raw = re.sub(r'^.*?<pre\b[^>]*>|</pre>.*$', '', raw, flags=re.IGNORECASE | re.DOTALL)
            text = html.unescape(re.sub(r'</?code\b[^>]*>', '', raw, flags=re.IGNORECASE))
            before = [line for line in lines[:i] if line.strip()]
            blocks.append(('', text.strip('\n'), i, j, before[-1] if before else ''))
            i = j + 1
            continue
        m = FENCE_OPEN.match(lines[i])
        if not m or (m.group('fence')[0] == '`' and '`' in m.group('info')):
            i += 1
            continue
        depth, fence = m.group('quote').count('>'), m.group('fence')
        indent = len(m.group('indent').expandtabs())
        close = re.compile(r'^(?:[ \t]*>){%d}[ \t]*%s+[ \t]*$' % (depth, re.escape(fence[0] * len(fence))))
        j = i + 1
        while j < len(lines) and not close.match(lines[j]):
            j += 1
        text = '\n'.join(unquote(line, depth, indent) for line in lines[i + 1:j])
        info = m.group('info').strip().split()
        before = [unquote(line, depth, 0) for line in lines[:i] if unquote(line, depth, 0).strip()]
        blocks.append((info[0].lower() if info else '', text, i, j, before[-1] if before else ''))
        i = j + 1
    return blocks


def code_blocks(reply):
    """[(language, lines)] for each fenced code block in the reply."""
    return [(lang, text.strip().splitlines()) for lang, text, _, _, _ in fenced_blocks(reply)]


def prose(reply):
    """The reply without its fenced blocks."""
    lines = reply.split('\n')
    for _, _, first, last, _ in reversed(fenced_blocks(reply)):
        del lines[first:last + 1]
    return '\n'.join(lines)


def example_label(line):
    """True when the line before a block labels it as not to be run (EXAMPLE_LABEL)."""
    text = re.sub(r'^\s*([-*+]|\d+[.)])\s+', '', line.strip())
    text = re.sub(r'(\*\*|__)', '', text).strip()
    return bool(EXAMPLE_LABEL.fullmatch(text))


def runnable_blocks(reply):
    """(text, lines) for each block the operator is to run: in a shell language or untagged,
    and not labelled as an example or as output. lines are the stripped non-blank lines."""
    blocks = []
    for lang, text, _, _, label in fenced_blocks(reply):
        if lang not in RUN_LANGS or example_label(label):
            continue
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        if lines:
            blocks.append((text, lines))
    return blocks


def tokens(line):
    """The shell tokens of one line (quotes removed, so a quoted string is one token), or None
    when it cannot be split."""
    try:
        lex = shlex.shlex(line, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        return None


def command_lines(text):
    """(tokens, heredoc) for each line of a shell text, joining lines that end in a backslash;
    a here-document's body is given with the line that starts it, never as lines of its own.
    tokens is None for a line that cannot be split."""
    lines = re.sub(r'\\\n', ' ', text).split('\n')
    i = 0
    while i < len(lines):
        toks = tokens(lines[i])
        i += 1
        heredoc = None
        if toks:
            marks = [k for k, t in enumerate(toks) if t in ('<<', '<<-') and k + 1 < len(toks)]
            if marks:
                delim, body = toks[marks[0] + 1], []
                while i < len(lines) and lines[i].strip() != delim:
                    body.append(lines[i])
                    i += 1
                i += 1
                heredoc = '\n'.join(body)
        yield toks, heredoc


def simple_commands(toks):
    """[(words, separator after)] for the simple commands in a token list, with a leading
    `timeout <n>` dropped, so words[0] is the command run."""
    commands, words = [], []
    for t in toks + [None]:
        if t is None or t in SEPS:
            while len(words) >= 2 and words[0] == 'timeout':
                words = words[2:]
            commands.append((words, t))
            words = []
        else:
            words.append(t)
    return commands


def norm(path):
    return os.path.normpath(os.path.expanduser(path))


def file_text(files, path):
    """The content the turn last wrote to path (matching a relative path by its end), or None."""
    if path in files:
        return files[path]
    if not os.path.isabs(path):
        found = [p for p in files if p.endswith('/' + path)]
        if len(found) == 1:
            return files[found[0]]
    return None


def shell_actions(command):
    """('write', path, content or None), ('copy', path) and ('check', path) for one Bash
    command, in order: a write by `cat > <file> <<EOF` or `tee <file> <<EOF` (content known)
    or any other redirect (content unknown); `wl-copy [-n] < <file>` run as a command; and
    the check in exactly the plain form `wl-paste -n | cmp -s - <file> && echo <word>`, on a
    line with no `||` and no `!`, so no fallback can hide a failed check. Words inside quotes
    or arguments never count."""
    actions = []
    for toks, heredoc in command_lines(command):
        if not toks:
            continue
        commands = simple_commands(toks)
        for n, (words, sep) in enumerate(commands):
            if not words:
                continue
            for k, word in enumerate(words[:-1]):
                if word in ('>', '>>', '>|') and words[k + 1] != '/dev/null':
                    known = heredoc is not None and word != '>>' and words[0] == 'cat'
                    actions.append(('write', norm(words[k + 1]), heredoc if known else None))
            if words[0] == 'tee' and heredoc is not None:
                for target in words[1:]:
                    if not target.startswith('-') and target not in ('<<', '<<-'):
                        actions.append(('write', norm(target), heredoc))
                        break
            if words[0] == 'wl-copy' and '<' in words[:-1]:
                actions.append(('copy', norm(words[words.index('<') + 1])))
            if words == ['wl-paste', '-n'] and sep == '|' and n + 2 < len(commands) \
                    and '||' not in toks and '!' not in toks:
                (cmp, after), (echo, _) = commands[n + 1], commands[n + 2]
                if len(cmp) == 4 and cmp[:3] == ['cmp', '-s', '-'] and after == '&&' \
                        and echo[:1] == ['echo']:
                    actions.append(('check', norm(cmp[3])))
    return actions


def clipboard_text(calls):
    """The text the turn's last copy put on the clipboard, when a later `wl-paste | cmp`
    compared the clipboard with the same file, still holding that text; otherwise None.

    The text comes from the turn's own writes of that file: a Write call, or a here-document
    in a Bash call. A file whose content the turn did not write (an Edit, a redirect, a file
    written before the turn) gives None."""
    files, copied, checked = {}, None, None
    for call in calls:
        try:
            data = json.loads(call)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        if isinstance(data.get('command'), str):
            for action in shell_actions(data['command']):
                if action[0] == 'write':
                    files[action[1]] = action[2]
                elif action[0] == 'copy':
                    copied, checked = (action[1], file_text(files, action[1])), None
                elif copied and action[1] == copied[0] and copied[1] is not None \
                        and file_text(files, action[1]) == copied[1]:
                    checked = copied[1]
        elif isinstance(data.get('file_path'), str) and ('content' in data or 'old_string' in data):
            content = data.get('content')
            files[norm(data['file_path'])] = content if isinstance(content, str) else None
    return checked


def same_text(a, b):
    """True when two texts match, ignoring trailing spaces and blank lines at either end."""
    def clean(s):
        return '\n'.join(line.rstrip() for line in s.strip('\n').splitlines()).strip()
    return clean(a) == clean(b)


def copied_and_checked(calls, blocks):
    """True when the turn copied one of the blocks' text with wl-copy from a file it wrote,
    and checked the clipboard against that same file with `wl-paste | cmp`."""
    text = clipboard_text(calls)
    return text is not None and any(same_text(text, block) for block in blocks)


def wraps_whole(body):
    """True when one `{ ...; } 2>&1 | tee <LOG>` encloses every command of the body."""
    lines = list(command_lines('\n'.join(body)))
    if not lines or not lines[0][0] or lines[0][0][0] != '{':
        return False
    depth = 0
    for n, (toks, _) in enumerate(lines):
        toks = toks or []
        for k, t in enumerate(toks):
            start = k == 0 or toks[k - 1] in SEPS
            if t == '{' and start:
                depth += 1
            elif t == '}' and start:
                depth -= 1
                if depth == 0:
                    rest = toks[k + 1:]
                    if rest[5:6] == ['-a']:
                        del rest[5]
                    return (n == len(lines) - 1 and len(rest) == 6
                            and rest[:5] == ['2', '>&', '1', '|', 'tee'] and bool(LOG.fullmatch(rest[5])))
    return False


def single_command(line):
    """True when the line is one simple command, with no ;, &&, || or pipe."""
    toks = tokens(line)
    return toks is not None and not any(t in CHAINS for t in toks)


def block_logged(lines):
    """True when a block to be run is wrapped as a whole in the logging wrapper (optionally
    followed by `ssh -T git@github.com` as its last line); or is one prompting command alone
    in its block; or has only lines that each set, export, clear or change directory, with
    no chain and no prompt."""
    body = [line for line in lines if not line.startswith('#')]
    if not body:
        return True
    if len(body) == 1 and PROMPTS.search(body[0]) and single_command(body[0]):
        return True
    if all(SETTER.match(line) and not NOT_SETTER.search(line) and not PROMPTS.search(line)
           and single_command(line) for line in body):
        return True
    if body[-1] == SSH and len(body) > 1:
        body = body[:-1]
    return wraps_whole(body)


def handoff_problems(reply, calls):
    """The reasons the reply breaks the SSH, copy and logging rules; calls None skips the copy
    check, which needs the turn's tool calls."""
    problems = []
    blocks = code_blocks(reply)
    ssh_blocks = ['\n'.join(lines) for _, lines in blocks if lines and lines[-1].strip() == SSH]
    if SSH.lower() in prose(reply).lower() and not ssh_blocks:
        problems.append(SSH_REASON)
    is_step = bool(STEP.search(reply))
    runnable = runnable_blocks(reply)
    candidates = [text for text, _ in runnable] + ssh_blocks
    if candidates and calls is not None and not copied_and_checked(calls, candidates):
        problems.append(COPY_REASON)
    unlogged = [lines[0] for _, lines in runnable if not block_logged(lines)]
    if unlogged:
        problems.append(WRAP_REASON.format(first='; '.join(f'`{line[:80]}`' for line in unlogged)))
    if is_step and not NEXT_REPLY.search(reply[-TAIL:]):
        problems.append(NEXT_REASON)
    return problems


def brief_missing(reply, start):
    """The parts of the fixed form missing from the brief that starts at start."""
    brief = reply[start:]
    heading = HEADING.search(brief)
    if heading:
        brief = brief[:heading.start()]
    first_line = brief.find('\n', len(brief) - len(brief.lstrip()))
    following = DECISION.search(brief, first_line) if first_line >= 0 else None
    if following:
        brief = brief[:following.start()]
    missing = []
    if not (URL.search(brief) and QUOTED.search(brief)):
        missing.append('a passage quoted word for word with its URL')
    if not (OPTIONS.search(brief) and OPTION_A.search(brief) and OPTION_B.search(brief)):
        missing.append('an "Options" part with options A and B')
    return missing + recommendation_missing(brief)


def recommendation_missing(brief):
    """The parts of the Recommendation missing from the brief (the decision-brief skill)."""
    options = OPTIONS.search(brief)
    recommendation = RECOMMENDATION.search(brief, options.end() if options else 0)
    listed = brief[options.end() if options else 0:recommendation.start() if recommendation else len(brief)]
    letters = [letter for letter in LETTERS if OPTION_LABELS[letter].search(listed)]
    missing = []
    rest = brief
    chosen = None
    if recommendation and (not letters or recommendation.group(7) in letters):
        chosen = recommendation.group(7)
        rest = brief[recommendation.end():]
    else:
        missing.append('a "Recommendation: <letter>, <short name>" heading or bold label of its '
                       'own naming one of the options (' + (', '.join(letters) or 'A, B') +
                       '), not a recommendation inside a paragraph')
    why_not = WHY_NOT.search(rest)
    why = WHY.search(rest)
    if not why or (why_not and why.start() > why_not.start()) or not BULLET.search(
            rest, why.end(), why_not.start() if why_not and why_not.start() > why.start() else len(rest)):
        missing.append('a "**Why:**" label with at least one bullet after it, each tied to a quoted '
                       'standard or a stated fact')
    others = [letter for letter in letters if letter != chosen] if chosen else []
    if not why_not:
        missing.append('a "**Why not the others:**" label with one line per option not chosen' +
                       (' (' + ', '.join(others) + ')' if others else ''))
    else:
        label = why_not.group(0)
        part = rest[why_not.end():]
        uncovered = [letter for letter in others
                     if not re.search(r'\b' + letter + r'\b', label[label.find('not') + 3:])
                     and not names_option(letter).search(part)]
        if uncovered:
            missing.append('a line under "**Why not the others:**" for option ' + ', '.join(uncovered) +
                           ', starting with its letter')
    return missing


def decision_problems(reply):
    """The reason a decision brief in the reply lacks a part of the fixed form, if any."""
    text = prose(reply)
    found = list(DECISION.finditer(text))
    if not found:
        return []
    problems = []
    if len(found) > 1:
        problems.append(ONE_PER_REPLY_REASON.format(
            lines='; '.join('"' + m.group(0).strip() + text[m.end():].split('\n', 1)[0][:60] + '"'
                            for m in found)))
    for number, match in enumerate(found, 1):
        missing = brief_missing(text, match.start())
        if missing:
            where = ' (brief ' + str(number) + ' of ' + str(len(found)) + ')' if len(found) > 1 else ''
            problems.append(DECISION_REASON.format(missing='; '.join(missing) + where))
    return problems


def answer_problems(reply):
    """The reason the written next reply answers a decision whose brief is not here, if any."""
    replies = list(NEXT_REPLY.finditer(reply))
    if not replies:
        return []
    line = reply[replies[-1].end():].split('\n', 1)[0]
    answer = REPLY_ANSWER.search(line)
    if not answer:
        return []
    step = answer.group(1)
    names_step = re.compile(r'(?<![\d.])' + re.escape(step) + r'(?!\.?\d)')
    headings = [h for h in DECISION_HEADING.finditer(reply[:replies[-1].start()])
                if names_step.search(h.group(0))]
    best = None
    for heading in headings:
        missing = brief_missing(reply[:replies[-1].start()], heading.start())
        if not missing:
            return []
        if best is None or len(missing) < len(best):
            best = missing
    if best is None:
        found = 'No heading containing "Decision" names step ' + step + '.'
    else:
        found = 'The brief for step ' + step + ' lacks: ' + '; '.join(best) + '.'
    return [ANSWER_REASON.format(line=line.strip(), step=step, found=found)]


def entry_time(entry):
    """The entry's timestamp in Unix seconds, or None."""
    stamp = entry.get('timestamp')
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def stop_entry(entry, state):
    """Read one transcript entry for an "Agents stopped at threshold:" line (with its time) or
    an agent launched or resumed, in order."""
    content = (entry.get('message') or {}).get('content')
    if entry.get('type') == 'assistant':
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get('type') == 'text' and STOPPED.search(block.get('text') or ''):
                state['stops'].append(entry_time(entry))
        return
    for text in entry_texts(content):
        launched = ('Async agent launched' in text or 'Fork started' in text) and AGENT_LAUNCH.search(text)
        if launched or AGENT_RESUMED.search(text):
            state['stops'] = []  # a launch or resume voids every stop line before it


def stop_recorded(path, since):
    """True when the transcript has an "Agents stopped at threshold:" line written at or after
    since (Unix seconds), with no agent launched or resumed after it. A line with no timestamp
    counts; an unreadable transcript records nothing."""
    state = scan(path)
    return bool(state) and any(when is None or when >= since for when in state['stops'])


def usage_problems(path, reply, now, presence=None):
    """The reason to stop the background agents, if any: claude_usage.should_stop(), the stop
    on readings or the operator's fixed threshold."""
    if usage is None:
        return []
    try:
        due = usage.should_stop(usage.load(), usage.load_history(), now, usage.threshold_override(), presence)
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return []
    if not due or STOPPED.search(reply or ''):
        return []
    if path and stop_recorded(path, min(start for _, _, start, _ in due)):
        return []
    record = usage.load() or {}
    figures = []
    for key, name, _ in usage.WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if isinstance(pct, (int, float)):
            figures.append(f'{name} {pct:.0f}%' + (f', resets {usage.ny_time(reset, with_date=True)} New York'
                                                   if isinstance(reset, (int, float)) else ''))
    return [USAGE_REASON.format(windows=' and '.join(name for name, _, _, _ in due),
                                basis='; '.join(basis for _, _, _, basis in due),
                                figures='; '.join(figures), restart=usage.restart_text(due, presence))]


# Nothing ends with no way back (the operator's order, decision log, 2026-12-30): a session acts
# only on an event, so a turn that ends with no background agent or background command running
# needs a resume scheduled by the deadline. The deadline's parts: the slack after the hold lifts
# or the restart, the wait while agents are due, and the wait after a scanner run that found
# nothing (a rescan).
RESUME_PROMPT = ('Pace check: resume from ~/.local/state/russetleaf/resume.md; resume any agent stopped by '
                 'the limit with SendMessage, then start background work to the pace')
RESUME_SLACK, RESUME_DUE, RESUME_RESCAN = 5 * 60, 30 * 60, 60 * 60
# ScheduleWakeup's delay is clamped to this range; a recurring CronCreate job expires after 30 days
# unless its result gives maxAgeMs.
WAKE_MIN, WAKE_MAX, CRON_MAX_AGE = 60, 3600, 30 * 86400
# The tool results that start and cancel wake sources (samples in the tests).
SHELL_LAUNCH = re.compile(r'Command running in background with ID: (\w+)')
CRON_ID = re.compile(r'Scheduled (?:one-shot task|recurring job) (\w+)')
CRON_CANCELLED = re.compile(r'Cancelled job (\w+)')
# A Monitor's start ("Monitor started (task <id>, expires in 5m ..."; its result's toolUseResult
# gives taskId, timeoutMs and persistent) and its end notice ("[Monitor expired ...").
MONITOR_START = re.compile(r'Monitor started \(task (\w+)(?:, expires in (\d+)\s*([smh]))?')
MONITOR_END = re.compile(r'<task-id>(\w+)</task-id>(?:(?!</task-notification>).)*?\[Monitor expired', re.DOTALL)
SECONDS = {'s': 1, 'm': 60, 'h': 3600}
# The tool calls whose results start or cancel a wake source.
WAKE_TOOLS = ('CronCreate', 'CronDelete', 'ScheduleWakeup', 'Monitor')
# The five cron fields' ranges: minute, hour, day of the month, month, day of the week (0 or 7
# is Sunday).
CRON_FIELDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
RESUME_REASON = (
    'Nothing will wake this session once the turn ends: no background agent, background command or '
    'monitor is running, and no resume is scheduled for {deadline} New York or earlier ({why}).{later} CLAUDE.md '
    '("Nothing ends with no way back"): a Claude Code session acts only on an event (an operator message, '
    'a background task\'s notice or a scheduled job). Before ending the turn, schedule a one-shot '
    'CronCreate job (recurring false) for {at} New York, cron "{cron}", with the prompt "' + RESUME_PROMPT +
    '"; or start background agents now if the pace allows. The hook never blocks twice in a row, so this '
    'is the one chance to schedule it.'
)


def cron_field(text, low, high):
    """The values one cron field matches: numbers, `*`, `*/n`, `a-b`, `a-b/n`, `a/n` and lists of
    them. Raises ValueError for anything else (names, `?`, `L`) or a value out of range."""
    values = set()
    for part in text.split(','):
        step = 1
        if '/' in part:
            part, step_text = part.split('/', 1)
            step = int(step_text)
            if step < 1:
                raise ValueError(text)
        if part == '*':
            start, end = low, high
        elif '-' in part:
            first, last = part.split('-', 1)
            start, end = int(first), int(last)
        else:
            start = int(part)
            end = high if step > 1 else start
        if not low <= start <= end <= high:
            raise ValueError(text)
        values.update(range(start, end + 1, step))
    return values


def cron_next(expr, after):
    """The first time after `after` (Unix seconds) that a 5-field cron expression matches, read in
    New York local time, as CronCreate reads it; None when it cannot be parsed or matches nothing
    within 400 days. Day of the month and day of the week, both restricted, match either way."""
    fields = str(expr or '').split()
    if len(fields) != 5:
        return None
    try:
        minutes, hours, days, months, weekdays = [cron_field(f, low, high)
                                                  for f, (low, high) in zip(fields, CRON_FIELDS)]
    except ValueError:
        return None
    weekdays = {day % 7 for day in weekdays}
    any_day, any_weekday = fields[2].startswith('*'), fields[4].startswith('*')
    zone = usage.NEW_YORK
    day = datetime.fromtimestamp(after, zone).date()
    for _ in range(400):
        on_day, on_weekday = day.day in days, (day.weekday() + 1) % 7 in weekdays
        if any_day and any_weekday:
            match = True
        elif any_day or any_weekday:
            match = on_weekday if any_day else on_day
        else:
            match = on_day or on_weekday
        if day.month in months and match:
            # On the spring-forward day a local time in the skipped hour (02:30) is read with the
            # offset before the change, an hour later in the day (03:30 EDT), so the day's times
            # are sorted after conversion; on the fall-back day a repeated time is its first.
            times = sorted(datetime(day.year, day.month, day.day, hour, minute, tzinfo=zone).timestamp()
                           for hour in hours for minute in minutes)
            later = [when for when in times if when > after]
            if later:
                return later[0]
        day += timedelta(days=1)
    return None


def scheduled_turn(entry):
    """True for a turn started by a scheduled job (CronCreate or ScheduleWakeup)."""
    origin = entry.get('origin')
    return entry.get('type') == 'user' and (entry.get('turnOrigin') == 'scheduled'
                                            or (isinstance(origin, dict) and origin.get('kind') == 'scheduled'))


def same_prompt(prompt, text):
    """True when a scheduled turn's text is the job's prompt (or starts with its first 200
    characters)."""
    prompt, text = str(prompt or '').strip(), (text or '').strip()
    return bool(prompt) and (text == prompt or text.startswith(prompt[:200]))


def end_tasks(text, state):
    """Mark the shells and monitors a text ends as ended."""
    for task in ended_tasks(text) + MONITOR_END.findall(text):
        if task in state['shells']:
            state['shells'][task] = False
        if task in state['monitors']:
            state['monitors'][task]['alive'] = False


def wake_entry(entry, state):
    """Read one transcript entry for the wake sources."""
    for text in queued_texts(entry):
        end_tasks(text, state)
    if entry.get('type') == 'system' and entry.get('subtype') == 'scheduled_task_fire' \
            and isinstance(entry.get('taskId'), str):
        state['fired'].add(entry['taskId'])
    if entry.get('type') not in ('assistant', 'user'):
        return
    content = (entry.get('message') or {}).get('content')
    when = entry_time(entry)
    calls = state['calls']
    if entry.get('type') == 'assistant':
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get('type') == 'tool_use' and block.get('name') in WAKE_TOOLS:
                calls[block.get('id')] = (block.get('name'), block.get('input') or {}, when)
                if block.get('name') == 'ScheduleWakeup':
                    state['call_ids'].add(str(block.get('id')))
        return
    if scheduled_turn(entry):
        text = '\n'.join(entry_texts(content))
        for job_id, job in state['jobs'].items():
            if not job['recurring'] and same_prompt(job['prompt'], text):
                state['fired'].add(job_id)
    details = entry.get('toolUseResult') if isinstance(entry.get('toolUseResult'), dict) else {}
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict) or block.get('type') != 'tool_result' or block.get('is_error'):
            continue
        text = '\n'.join(entry_texts(block.get('content')))
        for shell in SHELL_LAUNCH.findall(text):
            state['shells'].setdefault(shell, True)
        name, args, called = calls.pop(block.get('tool_use_id'), (None, {}, None))
        state['call_ids'].discard(block.get('tool_use_id'))
        args = args if isinstance(args, dict) else {}
        start = called or when
        if name == 'CronCreate':
            found = CRON_ID.search(text)
            job = found.group(1) if found else details.get('id') if isinstance(details.get('id'), str) else None
            if job and job not in state['jobs'] and job not in state['deleted']:
                recurring = 'one-shot' not in text if found else args.get('recurring') is not False
                own = details if details.get('id') == job else {}
                fire, age = own.get('nextFireAt'), own.get('maxAgeMs')
                state['jobs'][job] = {'cron': args.get('cron'), 'prompt': args.get('prompt'),
                                      'recurring': recurring, 'created': start,
                                      'fire': fire / 1000 if isinstance(fire, (int, float)) else None,
                                      'max_age': age / 1000 if isinstance(age, (int, float)) else CRON_MAX_AGE}
        elif name == 'CronDelete':
            found = CRON_CANCELLED.search(text)
            job = found.group(1) if found else args.get('id')
            if job:
                state['deleted'].add(job)
                state['jobs'].pop(job, None)
        elif name == 'ScheduleWakeup':
            if args.get('stop') is True:
                state['wake'] = None
            else:
                delay = args.get('delaySeconds')
                delay = min(WAKE_MAX, max(WAKE_MIN, delay)) if isinstance(delay, (int, float)) else WAKE_MIN
                state['wake'] = {'fire': None if start is None else start + delay}
        elif name == 'Monitor':
            found = MONITOR_START.search(text)
            task = details.get('taskId') if isinstance(details.get('taskId'), str) else found and found.group(1)
            if task:
                timeout = details.get('timeoutMs')
                if isinstance(timeout, (int, float)):
                    length = timeout / 1000
                elif found and found.group(2):
                    length = int(found.group(2)) * SECONDS[found.group(3)]
                else:
                    length = None
                persistent = details.get('persistent') is True
                expires = None if persistent or length is None or start is None else start + length
                state['monitors'][task] = {'alive': True, 'expires': expires}
    for text in entry_texts(content):
        end_tasks(text, state)


def wake_sources(path, now):
    """(running, resumes): the background shell commands and monitors still running (their task
    IDs), and the fire time of each resume still pending (None when it cannot be known), from
    the transcript; None when it cannot be read.

    A shell runs from the tool result "Command running in background with ID: <id>" until a
    task notification gives it a final status or TaskStop stops it. A monitor runs from "Monitor
    started (task <id>, ...)" until it expires (its result's timeoutMs, else the "expires in"
    of its text, after its start; never for a persistent one), a notice says it expired, or a
    final status or TaskStop ends it. A CronCreate job is pending from its successful result
    (the job ID from the result) until a CronDelete cancels it; a one-shot job also ends once it
    fires: its fire time (the result's nextFireAt, else the next match of its cron after it was
    created) has passed, a system entry records the job's firing (scheduled_task_fire with its
    taskId), or a later scheduled turn carries its prompt. A recurring job's next fire is the
    next match after now, until it expires. The last ScheduleWakeup is pending until its fire
    time (its entry's time plus delaySeconds, clamped to 60 to 3600 seconds); one with stop true
    cancels it."""
    state = scan(path)
    if state is None:
        return None
    resumes = []
    for job_id, job in state['jobs'].items():
        if job['recurring']:
            if job['created'] is not None and now - job['created'] > job['max_age']:
                continue
            resumes.append(cron_next(job['cron'], now))
            continue
        if job_id in state['fired']:
            continue
        fire = job['fire']
        if fire is None and job['created'] is not None:
            fire = cron_next(job['cron'], job['created'])
        if fire is not None and fire <= now:
            continue
        resumes.append(fire)
    wake = state['wake']
    if wake is not None and (wake['fire'] is None or wake['fire'] > now):
        resumes.append(wake['fire'])
    running = {shell for shell, alive in state['shells'].items() if alive}
    running |= {task for task, monitor in state['monitors'].items()
                if monitor['alive'] and (monitor['expires'] is None or monitor['expires'] > now)}
    return running, resumes


def resume_minute(deadline, now):
    """The minute to suggest for the resume: the deadline's minute, a minute earlier when that
    is :00 or :30 (the busiest minutes for scheduled jobs)."""
    when = int(deadline // 60 * 60)
    if datetime.fromtimestamp(when, usage.NEW_YORK).minute in (0, 30) and when - 60 > now:
        when -= 60
    return when


def resume_deadline(reply, path, record, now, presence):
    """(deadline, why, stopped) for the resume, or None when the check does not apply (a stop
    due and not yet recorded, which the stop's own rule handles, or no pacing plan); stopped is
    True after a recorded usage stop."""
    history = usage.load_history()
    due = usage.should_stop(record, history, now, usage.threshold_override(), presence)
    if due:
        if not (STOPPED.search(reply) or stop_recorded(path, min(start for _, _, start, _ in due))):
            return None
        restart = usage.restart_time(due, presence)
        if restart is None:
            return now + RESUME_DUE, 'agents are stopped at a usage limit with no known reset', True
        return restart + RESUME_SLACK, (f'agents are stopped at a usage limit until the restart at '
                                        f'{usage.ny_time(restart)} New York'), True
    plan = usage.pace_plan(record, history, now, presence)
    if not plan:
        return None
    if not plan['hold']:
        return now + RESUME_DUE, (f'the pace allows agents now: floor {plan["agents_floor"]}, ceiling '
                                  f'{plan["agents_ceiling"]}'), False
    lifts = usage.hold_lifts_at(record, history, now, presence)
    if lifts is None:
        return now + RESUME_DUE, f'the pace holds with no known end: {plan["hold"]}', False
    return lifts + RESUME_SLACK, (f'the pace holds, and lifts or must be checked again by about '
                                  f'{usage.ny_time(lifts)} New York: {plan["hold"]}'), False


def resume_problems(reply, path, now, presence=None):
    """The reason the turn would end with nothing to wake the session again, if any: no
    background agent or background command running, and no resume pending by the deadline.
    Missing or stale usage, an unreadable transcript and any error never block."""
    if not path:
        return []
    try:
        record = usage_record(now)
        if record is None:
            return []
        reply = reply or ''
        found = resume_deadline(reply, path, record, now, presence)
        if found is None:
            return []
        deadline, why, stopped = found
        # A scanner run that found nothing allows a rescan later, never a restart after a stop.
        if not stopped and deadline < now + RESUME_RESCAN and scanner_line(reply, now):
            deadline = now + RESUME_RESCAN
            why += '; the scanner found no work, so a rescan within 60 minutes'
        agents = running_agents(path, every=True)
        if agents is None or agents:
            return []
        found = wake_sources(path, now)
        if found is None:
            return []
        running, resumes = found
        if running or any(fire is None or fire <= deadline for fire in resumes):
            return []
        later = min(resumes, default=None)
        at = resume_minute(deadline, now)
        local = datetime.fromtimestamp(at, usage.NEW_YORK)
        return [RESUME_REASON.format(
            deadline=usage.ny_time(deadline, with_date=True), why=why,
            later='' if later is None else f' The resume scheduled for {usage.ny_time(later, with_date=True)} '
                                           'New York is after that.',
            at=usage.ny_time(at, with_date=True), cron=f'{local.minute} {local.hour} {local.day} {local.month} *')]
    except Exception:  # noqa: BLE001 - the check fails open, like the rest of the hook
        return []


# Runs waiting for a deployment approval are hand-offs (decision log, 2026-12-30). The five
# repos' main clones, the installed rl-agent-gh, and one deadline for all the lookups, under the
# hook's 10-second limit in .claude/settings.json. The tests point CLONE_ROOT at an empty folder.
REPOS = ('russetleaf-docs', 'russetleaf-gitops', 'russetleaf-infra', 'russetleaf-llm-summarizer',
         'russetleaf-wordpress')
CLONE_ROOT = os.path.join(os.path.expanduser('~'), 'GitHub')
AGENT_GH = os.path.join(os.path.expanduser('~'), '.local', 'bin', 'rl-agent-gh')
WAITING_TIMEOUT = 6
WAITING_FIELDS = 'databaseId,url,createdAt,workflowName'
# The last lookup's result and the operator prompt it belongs to, in ~/.local/state/russetleaf/.
WAITING_CACHE = 'waiting-runs.json'
WAITING_REASON = (
    'GitHub Actions runs are waiting for a deployment approval and are not listed: {runs}. '
    'CLAUDE.md ("State files", open-items.md): a run waiting for an approval (an environment with '
    'required reviewers, such as plan or apply in russetleaf-infra) is a hand-off, listed in '
    'open-items.md\'s Decisions section with its run link and how long it has waited, and checked '
    'at every reply. {where} Add each run there now, for example "Waiting approvals: <repo> '
    '<workflow> run <link> (waiting 3 h)".'
)
WAITING_WARNING = (
    'Waiting approvals not fully checked ({causes}); the reply was not blocked for them. Check '
    'the five repos\' runs waiting for approval by hand.'
)
DECISIONS_SECTION = re.compile(r'^##\s+Decisions\b', re.IGNORECASE)
NEXT_H2 = re.compile(r'^##\s')
LIST_ITEM = re.compile(r'^([-*+]|\d+[.)])\s+\S')
BUDGET_REASON = (
    'The monthly budget review ({month}) is due and is not the first item {where}. The operator\'s '
    'rule (decision log, 2027-01-01; ADR 1072, decision 6): the budgets are reviewed on the first '
    'working day of each month, and until the month\'s review is done, "Monthly budget review '
    '({month})" is the first item of open-items.md\'s Decisions section and so the first of the '
    'reply\'s Open items. Present the budget review as the first item; it is recorded done only '
    'when the operator says so.'
)


def budget_review_due(now):
    """The label of the month whose budget review is due at Unix time `now` ("January 2027"), or
    None when none is due or the check cannot run (it fails open)."""
    if first_working_day is None:
        return None
    try:
        return first_working_day.review_due(now)
    except Exception:  # noqa: BLE001 - the budget check never blocks on its own error
        return None


def first_list_item(text):
    """The first top-level list line of `text`, or None."""
    for line in text.splitlines():
        if LIST_ITEM.match(line):
            return line
    return None


def budget_problems(reply, now, decisions):
    """The reason the due budget review is not the first Open item of the reply, or not the first
    item of open-items.md's Decisions section (decisions None skips the file), if any."""
    month = budget_review_due(now)
    if month is None:
        return []

    item = f'Monthly budget review ({month})'

    def names_review(line):
        return bool(line) and item.lower() in line.lower()

    items = action_items(reply)
    where = []
    if not items or not names_review(items[0]):
        where.append('of the reply\'s Open items')
    if decisions is not None and not names_review(first_list_item(decisions)):
        where.append('of the Decisions section of ~/.local/state/russetleaf/open-items.md (rewrite '
                     'and push it)')
    if not where:
        return []
    return [BUDGET_REASON.format(month=month, where=' or '.join(where))]


def waited_text(seconds):
    """A wait as "45 min" or "19 h"."""
    if seconds is None:
        return 'waiting since an unknown time'
    minutes = max(0, int(seconds // 60))
    return f'waiting {minutes} min' if minutes < 120 else f'waiting {minutes // 60} h'


def created_seconds(stamp):
    """An ISO 8601 time in Unix seconds, or None."""
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.fromisoformat(stamp.replace('Z', '+00:00')).timestamp()
    except ValueError:
        return None


def parse_runs(repo, out, now):
    """The waiting runs in rl-agent-gh's JSON output, or None when it is not a JSON list."""
    try:
        data = json.loads(out)
    except ValueError:
        return None
    if not isinstance(data, list):
        return None
    runs = []
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get('databaseId'), int):
            continue
        created = created_seconds(item.get('createdAt'))
        runs.append({'repo': repo, 'id': item['databaseId'], 'url': str(item.get('url') or ''),
                     'workflow': str(item.get('workflowName') or ''), 'created': created,
                     'waited': None if created is None else now - created})
    return runs


def waiting_runs(now):
    """(runs, warnings): the runs waiting for an approval in the five repos' clones, and why
    any repo could not be checked. Never raises; a missing clone is skipped."""
    clones = [(repo, os.path.join(CLONE_ROOT, repo)) for repo in REPOS
              if os.path.exists(os.path.join(CLONE_ROOT, repo, '.git'))]
    if not clones:
        return [], []
    if not os.access(AGENT_GH, os.X_OK):
        return [], [f'{AGENT_GH} is not installed']
    runs, warnings, procs = [], [], []
    for repo, path in clones:
        try:
            procs.append((repo, subprocess.Popen(
                [AGENT_GH, 'run', 'list', '--status', 'waiting', '--limit', '50', '--json', WAITING_FIELDS],
                cwd=path, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True)))
        except (OSError, ValueError) as error:
            warnings.append(f'{repo}: {error}')
    deadline = time.monotonic() + WAITING_TIMEOUT
    for repo, proc in procs:
        try:
            out, err = proc.communicate(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            # rl-agent-gh revokes its token on SIGTERM; the revocation is not waited for.
            proc.terminate()
            for pipe in (proc.stdout, proc.stderr):
                pipe.close()
            try:
                proc.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                proc.returncode = -1  # left to finish its revocation after the hook exits
            warnings.append(f'{repo}: no answer within {WAITING_TIMEOUT} s')
            continue
        except (OSError, ValueError) as error:
            warnings.append(f'{repo}: {error}')
            continue
        if proc.returncode != 0:
            first = (err or '').strip().splitlines()
            note = ', a token minted and not revoked: report it to the operator' if proc.returncode == 3 else ''
            warnings.append(f'{repo}: rl-agent-gh exited {proc.returncode}{note}'
                            + (f' ({first[-1][:160]})' if first else ''))
            continue
        found = parse_runs(repo, out, now)
        if found is None:
            warnings.append(f'{repo}: rl-agent-gh gave no JSON list')
            continue
        runs += found
    return runs, warnings


def state_path(name):
    """A file in ~/.local/state/russetleaf/."""
    return os.path.join(str(usage.STATE_DIR), name) if usage is not None \
        else os.path.expanduser(os.path.join('~/.local/state/russetleaf', name))


def prompt_key(path):
    """The key of the operator's last prompt in the transcript: its path and the prompt entry's
    uuid (or timestamp), or None when the transcript cannot be read or holds no operator prompt.
    Scheduled ticks and hook feedback are meta entries, never operator prompts. Read backward to
    the last operator prompt."""
    if not path:
        return None
    try:
        for entry in entries_backward(path):
            if input_kind(entry) == 'operator':
                mark = entry.get('uuid') or entry.get('timestamp')
                return f'{path}#{mark}' if isinstance(mark, str) and mark else None
    except OSError:
        return None
    return None


def cached_waiting_runs(path, now):
    """waiting_runs(now), run at most once per operator message (the operator's answer "A as
    refined", 2026-12-30): a Stop with the same prompt key as the saved result reuses it, with
    each wait measured again from the run's creation time."""
    key = prompt_key(path)
    cache = state_path(WAITING_CACHE)
    if key is not None:
        try:
            with open(cache, encoding='utf-8') as f:
                saved = json.load(f)
            if isinstance(saved, dict) and saved.get('key') == key \
                    and isinstance(saved.get('runs'), list) and isinstance(saved.get('warnings'), list):
                runs = [dict(run, waited=None if not isinstance(run.get('created'), (int, float))
                             else now - run['created'])
                        for run in saved['runs'] if isinstance(run, dict) and 'id' in run]
                return runs, [str(w) for w in saved['warnings']]
        except (OSError, ValueError):
            pass
    runs, warnings = waiting_runs(now)
    if key is not None:
        try:
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            temp = f'{cache}.{os.getpid()}.tmp'
            with open(temp, 'w', encoding='utf-8') as f:
                json.dump({'key': key, 'checked': now, 'runs': runs, 'warnings': warnings}, f)
            os.replace(temp, cache)
        except (OSError, ValueError, TypeError):
            pass
    return runs, warnings


def open_items_decisions():
    """The Decisions section of ~/.local/state/russetleaf/open-items.md, or None when the file
    cannot be read or has no such section."""
    path = os.path.join(str(usage.STATE_DIR), 'open-items.md') if usage is not None \
        else os.path.expanduser('~/.local/state/russetleaf/open-items.md')
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except (OSError, ValueError):
        return None
    found, inside = [], False
    for line in lines:
        if DECISIONS_SECTION.match(line):
            inside = True
        elif inside and NEXT_H2.match(line):
            break
        elif inside:
            found.append(line)
    return '\n'.join(found) if inside else None


def waiting_problems(reply, runs, decisions):
    """The reason waiting runs are missing from the reply's Open items section or from
    open-items.md's Decisions section (decisions None skips the file), if any."""
    section = open_items(reply) or ''
    missing = [run for run in runs if str(run['id']) not in section
               or (decisions is not None and str(run['id']) not in decisions)]
    if not missing:
        return []
    where = []
    if any(str(run['id']) not in section for run in missing):
        where.append('the reply\'s Open items section (an action item, or a line starting "Waiting '
                     'approvals:", which does not count as one of the three items)')
    if decisions is not None and any(str(run['id']) not in decisions for run in missing):
        where.append('the Decisions section of ~/.local/state/russetleaf/open-items.md (rewrite and '
                     'push it)')
    listed = '; '.join(f'{run["repo"]} {run["workflow"] or "workflow"} run {run["url"] or run["id"]} '
                       f'({waited_text(run["waited"])})' for run in missing)
    return [WAITING_REASON.format(runs=listed, where='Missing from ' + ' and '.join(where) + '.')]


def start_lookup(path, now):
    """Start cached_waiting_runs() in a thread; finish_lookup() collects its result."""
    box = {}

    def run():
        try:
            box['result'] = cached_waiting_runs(path, now)
        except Exception as error:  # noqa: BLE001 - the lookup warns, never blocks
            box['result'] = ([], [f'the lookup failed: {error}'])

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, box


def finish_lookup(lookup):
    """(runs, warnings) of a lookup start_lookup() started, waiting at most a little past its
    deadline; a lookup still running then warns."""
    thread, box = lookup
    thread.join(WAITING_TIMEOUT + 1)
    return box.get('result', ([], [f'the lookup did not finish within {WAITING_TIMEOUT + 1} s']))


def decide(data, now=None):
    """The hook's output for its input: None to let the stop through, or a block."""
    if data.get('stop_hook_active'):
        return None
    now = time.time() if now is None else now
    path = data.get('transcript_path') or ''
    reply, calls = read_turn(path) if path else (None, None)
    last = data.get('last_assistant_message')
    if isinstance(last, str) and last.strip():
        reply = last
    presence = presence_now(now, path)
    quiet = agent_turn(path)
    lookup = None
    if reply and not quiet:
        # Runs waiting for an approval, at most one lookup per operator message (decision log,
        # 2026-12-30, "A as refined"), started first so that its rl-agent-gh calls, which wait
        # on the network, overlap with the transcript's reading.
        lookup = start_lookup(path, now)
    stop = usage_problems(path, reply, now, presence)
    # On an agent-only turn the floor still holds: finished agents are replaced (2026-12-29).
    floor = floor_problems(reply or '', path, now, presence) if quiet else []
    # Nothing ends with no way back, on every turn (the operator's order, 2026-12-30).
    resume = resume_problems(reply, path, now, presence)
    if not reply:
        problems = stop + floor + resume
        return {'decision': 'block', 'reason': ' '.join(problems)} if problems else None
    if quiet:
        # No operator message since the last reply: the Open items section is not asked for.
        problems = floor
    elif not has_open_items(reply):
        problems = [REASON]
    elif not has_background_line(reply):
        problems = [BACKGROUND_REASON]
    elif not has_full_list_line(reply):
        problems = [FULL_LIST_REASON]
    elif not 1 <= len(action_items(reply)) <= MAX_ITEMS:
        problems = [ITEMS_REASON.format(count=len(action_items(reply)))]
    elif has_pointer(reply):
        problems = [POINTER_REASON]
    else:
        problems = budget_problems(reply, now, open_items_decisions())
        problems += count_problems(reply, running_agents(path) if path else None)
        problems += pace_problems(reply, path, now, presence)
    warnings = []
    if lookup is not None:
        runs, warnings = finish_lookup(lookup)
        problems += waiting_problems(reply, runs, open_items_decisions() if runs else None)
    problems += handoff_problems(reply, calls)
    problems += decision_problems(reply)
    problems += answer_problems(reply)
    problems = stop + problems + resume
    result = {'decision': 'block', 'reason': ' '.join(problems)} if problems else {}
    if warnings:
        result['systemMessage'] = WAITING_WARNING.format(causes='; '.join(warnings))
    return result or None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    result = decide(data if isinstance(data, dict) else {})
    if result:
        print(json.dumps(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
