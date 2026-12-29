#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code Stop hook: send a reply back if it breaks AGENTS.md's hand-off rules.

AGENTS.md (hand-offs), checked on every reply:

- **Open items:** the reply ends with an **Open items** section (decision log, 2026-12-18,
  2026-12-28): the next one to three action items for the operator, as numbered or bulleted
  lines (decisions first, then hand-offs; "1. None" when there are none), and a line naming
  the full list's file, `open-items.md` (`~/.local/state/russetleaf/open-items.md`, or its
  page in `russetleaf-agent-state` once that repository exists), which holds every item the
  agent has said it is going to do and has not finished.
- **Agent-only turns are quiet:** on a turn with no operator message since the last reply
  (only a task notification or an agent's hand-back or message), the Open items section, the
  background line and its count are not asked for, and an empty or one-line reply passes;
  the other checks below still apply to whatever the reply says. Decisions an agent's result
  raises go to the decision log, the spec and open-items.md, and the next reply to the
  operator lists them (decision log, 2026-12-28). The turn's kind is read from the
  transcript's source fields; when they are missing or unknown, it is an operator turn.
- **Idle capacity:** that section carries the line "Independent background work: <n
  running>", so whether a new batch of background work is due is visible on every reply
  (decision log, 2026-12-27 and 2026-12-28).
- **Background capacity is kept full:** the count on that line is enforced. Under 3, the
  reply is sent back unless it has a line starting "No background work available:" that
  names each queue checked (the decision queue's agent-settleable rows, the improvements
  list, the project review, the buildable-steps scan and draft PRs awaiting review); from 3
  to 9, unless it has a "Next batch:" line or that same line (decision log, 2026-12-28:
  agents were left idle for hours).
  The written count is also checked against the session's transcript, which records each
  agent's launch and end: a count above the transcript's is refused, and the floor is judged
  on the lower of the two. Claude Code's Stop input has no list of running agents, so the
  transcript is the only source; if its message formats change, the count reads low.
- **The full list in its file:** the section is found by its last heading anywhere in the
  reply; only list lines may follow it; the only pointer allowed is to `open-items.md`: a
  line that points to another reply ("the rest", "as in my earlier reply") instead of
  naming the file is sent back (decision log, 2026-12-28). Whether the items
  are ranked (decisions first, by what they unblock) is not checked; the rule is in
  AGENTS.md.
- **The SSH connection:** a reply that asks for `ssh -T git@github.com` gives it as the
  last line of a code block, never only in prose (decision log, 2026-12-21).
- **Copied one step at a time:** a reply with a shell code block for the operator to run
  (bash, sh, shell, zsh or console; with or without a **Step N** label), or a block ending
  in `ssh -T git@github.com`, has run `wl-copy` in the same turn, followed by a check of
  the clipboard with `wl-paste ... | cmp`; a block labelled on the line before it as an
  example or output ("Example:", "Output:", "Expected:", "(not to be run)"), or written as
  a text block, is not to be run and is exempt. A reply that gives a step ends with the
  next reply written out (`Reply: ...`). (Decision log, 2026-12-29: a one-line
  `gh pr merge` block with no Step label passed uncopied.)
- **Safe to paste:** every shell block to be run is wrapped as `{ <commands>; } 2>&1 | tee
  ~/.local/state/russetleaf/handoff/<name>.log`, optionally followed by
  `ssh -T git@github.com` as its last line; a command that prompts (sudo, ssh-add,
  bw unlock or bw login, read) in a block of its own, and a block that only sets, exports,
  unsets or changes directory, go unlogged (decision log, 2026-12-29).
- **Decision briefs follow a fixed form:** a reply with a decision (a heading or bold line
  starting "Decision", such as "**Decision 2 of 4: ...**") has, after it, a passage quoted
  word for word with its URL, an "Options" part with options A and B, and a
  "Recommendation" (decision log, 2026-12-27).
- **The written next reply answers a decision only beside its brief:** when the last
  `Reply:` line answers a step's decision (a step number, then a colon and a letter A to E,
  such as `4.7: C` or `5.6 decision 6: A`), the reply has a heading containing "Decision"
  that names the same step, followed by a full brief (a quoted passage with its URL,
  Options A and B, and a Recommendation). Reply lines that answer nothing (`next`, `ssh
  open`, `reply-line rule: yes`) pass (decision log, 2026-12-28).
- **The stop at the usage threshold:** when ~/.local/state/russetleaf/usage.json, which the
  status line writes (tools/claude_usage.py), shows a window at or above the threshold
  (claude_usage.threshold(), 90 per cent unless usage-threshold says otherwise), the reply is
  sent back, on every turn, agent-only turns included, with the order to stop every
  background agent, push the resume point and schedule the restart one minute after the
  later reset ("Work resumes by itself after a usage limit"). It is not sent back once a
  line starting "Agents stopped at threshold:" appears, in the reply or in the transcript
  since the window started, with no agent launched or resumed after it. Missing, unreadable
  or stale figures (saved more than 6 hours ago, or a window whose reset has passed) never
  block (decision log, 2026-12-29: overnight, turns started by agents' notices never see the
  UserPromptSubmit line, and a watch armed by hand is lost with the session).

Reads the hook's JSON from stdin. The reply is `last_assistant_message` when Claude Code
gives it, otherwise the text Claude wrote after the operator's last prompt, read from the
session's transcript; the transcript also gives the tool calls Claude made in the turn,
and without it the copy check is skipped. When a rule is broken, the hook blocks the stop
with the reasons, which Claude Code passes back to Claude to fix the reply. It never
blocks twice in a row (`stop_hook_active`), so it cannot loop, and it lets the stop
through when it cannot read the reply.

Configured in .claude/settings.json.
"""
import json
import re
import sys
import time
from datetime import datetime

try:
    import claude_usage as usage
except ImportError:  # The usage check fails open without its module.
    usage = None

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
                       r'\s*next batch:|.*open-items\.md)', re.IGNORECASE)
# The full list's file, which the section must name (decision log, 2026-12-28).
FULL_LIST = re.compile(r'open-items\.md', re.IGNORECASE)
# An action item: a top-level numbered or bulleted line, other than the background, batch and
# no-work lines and the line naming the full list's file. At most three (2026-12-28).
ACTION_ITEM = re.compile(r'^([-*+]|\d+[.)])\s+(?!(\*\*|__)?\s*(independent background work:|'
                         r'next batch:|no background work available:))', re.IGNORECASE)
MAX_ITEMS = 3
# Pointers to another reply that stand in for items; a line naming open-items.md, the full
# list's file, may point to it (decision log, 2026-12-28).
POINTER = re.compile(
    r'\bthe rest\b|\bas in my (earlier|last|previous|other)\b|\bsee the full list\b|'
    r'\bin the order of the full list\b|\bas listed in (the|my)\b|\bfull list in (the|my)\b|'
    r'\bsee (the|my) (earlier|last|previous) (reply|message|list)\b|\band so on\b|\betc\.',
    re.IGNORECASE)

SSH = 'ssh -T git@github.com'
FENCE = re.compile(r'^\s*```([^\n]*)\n(.*?)^\s*```', re.MULTILINE | re.DOTALL)
SHELL_LANGS = {'bash', 'sh', 'shell', 'zsh', 'console'}
# A shell block that is not for the operator to run: the line before it labels it as an
# example or as output ("Example:", "Output:", "Expected:", "... (not to be run):"), or its
# first line is such a comment ("# example", "# output"). Anything else is to be run
# (decision log, 2026-12-29: a one-line `gh pr merge` block with no Step label passed
# uncopied and unlogged).
EXAMPLE_LABEL = re.compile(
    r'^[\s>*_#-]*(\d+[.)]\s*)?(\*\*|__)?\s*(for example|example|sample|output|expected|illustration)\b|'
    r'\((example|sample|output|example output|expected output|not to be run|do not run|not run)\)|'
    r'\bnot to be run\b|\bdo not run\b', re.IGNORECASE)
EXAMPLE_COMMENT = re.compile(r'^#\s*(example|sample|output|not to be run|do not run)\b', re.IGNORECASE)
# The copy and its check, in the turn's Bash calls: wl-copy run as a command (not a word in a
# grep pattern), then, after the last copy, the clipboard compared with `wl-paste ... | cmp`.
WL_COPY = re.compile(r'(^|[|;&(]\s*|\btimeout\s+\S+\s+|\bthen\s+)wl-copy\b', re.MULTILINE)
WL_CHECK = re.compile(r'\bwl-paste\b[^\n]*\|\s*cmp\b')
# The logging wrapper AGENTS.md ("Safe to paste") asks for on every copied block that does
# not prompt: `{ <commands>; } 2>&1 | tee ~/.local/state/russetleaf/handoff/<name>.log`.
WRAPPED = re.compile(r'^\{\s.*(;|\n)\s*\}\s*2>&1\s*\|\s*tee\s+(-a\s+)?'
                     r'~/\.local/state/russetleaf/handoff/[\w.-]+\.log$', re.DOTALL)
# A command that prompts goes in a block of its own, unlogged; so does a block that only
# sets, exports, unsets or changes directory for later blocks.
PROMPTS = re.compile(r'^(sudo|ssh-add|read|passwd)\b|\bbw (unlock|login)\b|^ssh -T git@github\.com$')
SETTER = re.compile(r'^(cd|export|unset|source|\.)(\s|$)')
STEP = re.compile(r'^\s*\*\*Step \d+[a-z]?\b', re.IGNORECASE | re.MULTILINE)
NEXT_REPLY = re.compile(r'^\s*(\*\*)?Reply:', re.IGNORECASE | re.MULTILINE)
BACKGROUND = re.compile(r'independent background work:', re.IGNORECASE)
# The count on that line, and the two lines that excuse a count under the floor.
BACKGROUND_COUNT = re.compile(r'independent background work:\s*(\*\*|__)?\s*(\d+)\b', re.IGNORECASE)
NO_WORK = re.compile(r'^\s*([-*]\s*)?(\*\*|__)?No background work available:', re.IGNORECASE | re.MULTILINE)
NEXT_BATCH = re.compile(r'^\s*([-*]\s*)?(\*\*|__)?Next batch:', re.IGNORECASE | re.MULTILINE)
FLOOR, TARGET = 3, 10
# The queues a "No background work available:" line must name, each with why it is empty.
QUEUES = (
    ('the decision queue\'s agent-settleable rows', re.compile(r'agent-settleable|decision queue', re.IGNORECASE)),
    ('the improvements list\'s open and Deferred rows', re.compile(r'improvements', re.IGNORECASE)),
    ('the project review\'s open findings', re.compile(r'project review', re.IGNORECASE)),
    ('the buildable-steps scan', re.compile(r'buildable', re.IGNORECASE)),
    ('draft PRs awaiting review', re.compile(r'draft (PR|pull request)', re.IGNORECASE)),
)
# A decision put to the operator: "**Decision ...", "## Decision ...", "Decision 2 of 4" (never
# "Decisions", as in the Open items list's "Decisions waiting").
DECISION = re.compile(r'^\s*(#{1,6}\s*)?(\*\*|__)?Decision(?!s)\b', re.MULTILINE)
URL = re.compile(r'https?://\S+')
QUOTED = re.compile(r'"[^"\n]{15,}"|“[^”]{15,}”|^\s*>\s*\S', re.MULTILINE)
OPTIONS = re.compile(r'^\s*([-*]\s*|\d+\.\s*)?(#{1,6}\s*)?(\*\*|__)?Options\b', re.MULTILINE | re.IGNORECASE)
RECOMMENDATION = re.compile(r'\bRecommendation\b', re.IGNORECASE)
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

RULE_OPEN = (
    'AGENTS.md (hand-offs, "Open items are listed until they are done"): every reply ends with '
    'an "Open items" section holding the next three action items for the operator, as numbered '
    'or bulleted lines (decisions first, ranked by what they unblock, then hand-offs; "1. None" '
    'when there are none), the line "Independent background work: <n running>", a "Next batch:" '
    'line where the floor needs it, and the path or link to the full list, '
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
    'AGENTS.md (hand-offs, "Agents are limited by decisions, not by number"): count the '
    'substantive background agents running (watchers and timers do not count), write the '
    'line in the Open items section, and when fewer than 3 run, start a new batch inside the '
    'plan, or propose it when it is outside the plan, in this reply.'
)
RULE = (
    'AGENTS.md (hand-offs, "Background capacity is kept full"): "while work that needs '
    'neither the operator nor the cluster exists ... the coding agent keeps at least 10 '
    'substantive background agents running, and whenever fewer than 3 run, it starts a new '
    'batch (inside the plan) or proposes one (outside it) in the same reply."'
)
COUNT_REASON = (
    'The "Independent background work:" line has no number of agents running. ' + RULE +
    ' Write the count, as "Independent background work: <n> running".'
)
LOW_REASON = (
    'Fewer than 3 substantive background agents are running. ' + RULE + ' Start a new batch '
    'now, in this reply, and update the count; or, only if no such work exists, add a line '
    'starting "No background work available:" that names each queue checked and why it is '
    'empty: {queues}.{missing}'
)
TARGET_REASON = (
    'Fewer than 10 substantive background agents are running. ' + RULE + ' Start more now, '
    'or add a "Next batch:" line saying what starts as soon as an agent finishes, or a '
    '"No background work available:" line naming each queue checked and why it is empty: '
    '{queues}.{missing}'
)
OVERSTATED_REASON = (
    'The reply says {written} background agents are running, but the session\'s transcript '
    'shows {real} (launched and not yet finished, stopped or handed back). ' + RULE +
    ' Write the real count, and start agents until it meets the rule.'
)
SSH_REASON = (
    'The reply mentions `ssh -T git@github.com` but no code block ends with it. AGENTS.md '
    '(hand-offs, "Copied one step at a time"): when your next action needs the SSH '
    'connection, `ssh -T git@github.com` is the last line of the step\'s copied block, or '
    'a block of its own, shown and copied with wl-copy; never ask for it in prose. Copy it '
    'now and show the block. If the reply only discusses the rule and asks for nothing, '
    'say so in one line.'
)
COPY_REASON = (
    'The reply gives shell commands for the operator to run (a bash or sh code block), but no '
    'wl-copy followed by a `wl-paste -n | cmp -s - <file>` check ran in this turn. AGENTS.md '
    '(hand-offs, "Copied one step at a time"): every step with commands is copied in the reply '
    'that gives it, and "the copy is checked, never assumed: after `wl-copy`, the agent compares '
    'the clipboard with what it copied (`wl-paste -n | cmp -s - <file>`)". Write the block to a '
    'file, copy it (`wl-copy -n < <file> >/dev/null 2>&1`), check it with `wl-paste -n | cmp -s - '
    '<file> && echo copied`, and say it is on the clipboard. A block that is not to be run is '
    'written as a text block, or labelled on the line before it ("Example:", "Output:", '
    '"Expected:", or "(not to be run)").'
)
WRAP_REASON = (
    'A shell block for the operator to run is not wrapped in the logging wrapper: {first}. '
    'AGENTS.md (hand-offs, "Safe to paste"): "Every copied block that does not prompt is '
    'wrapped so that its output also goes to a log the agent reads". Wrap it as '
    '`{{ <commands>; }} 2>&1 | tee ~/.local/state/russetleaf/handoff/<name>.log`, so the '
    'operator replies `next` without pasting; `ssh -T git@github.com` may follow the wrapper as '
    'the block\'s last line. A command that prompts (sudo, ssh-add, bw unlock, read) goes in a '
    'block of its own, unlogged, as does a block that only sets, exports, unsets or changes '
    'directory for later blocks. Copy the corrected block again and check the copy.'
)
DECISION_REASON = (
    'The reply puts a decision to the operator that is not in the fixed form. AGENTS.md '
    '(engineering practice, "Decision briefs follow a fixed form, checked before sending"): '
    'each decision is its own brief with the problem; the standard, quoted word for word '
    'with its URL and read in this session; options labelled A and B (and C), each with '
    'what gets built, its cost, its risk, the work left for later and any departure; and a '
    'recommendation tied to the standard. Missing: {missing}. Rewrite the brief; if the '
    'point has only one sensible answer, state it as the plan instead of asking.'
)
ANSWER_REASON = (
    'The reply written out at the end ("{line}") answers decision {step}, but this reply does '
    'not contain that decision\'s full brief. AGENTS.md (hand-offs, "Copied one step at a '
    'time"): "The reply written out may answer a decision only when the same message contains '
    'that decision\'s full brief; otherwise it names something that needs no decision, such '
    'as `next`, `ssh open` or a request for the next brief." {found} Either give the brief '
    'in this reply, under a heading containing "Decision" that names step {step}, with the '
    'standard quoted word for word with its URL, Options A and B, and a Recommendation; or '
    'change the reply line to one that answers nothing, such as a request for the brief.'
)
NEXT_REASON = (
    'The reply gives a step but does not end with the next reply written out. AGENTS.md '
    '(hand-offs, "Copied one step at a time"): every message ends with that next reply '
    'written out (for example "Reply: **next**"), after the Open items section.'
)
USAGE_REASON = (
    'Claude usage is at or above the threshold of {limit}% in the {windows} window ({figures}). '
    'AGENTS.md (hand-offs, "Work resumes by itself after a usage limit"): stop every background '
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
# from its launch ("Async agent launched" / "Fork started", with its agentId) until a
# task-notification for it, a hand-back message from it, a stop by TaskStop, or a summary
# line giving it a status other than running; a SendMessage that resumes it makes it running
# again. Watchers and timers are shell tasks with no agentId, so they are not counted.
AGENT_LAUNCH = re.compile(r'agentId: (a[0-9a-f]{8,})')
AGENT_NOTE = re.compile(r'<task-id>(\w+)</task-id>.*?<status>(\w+)</status>', re.DOTALL)
AGENT_HANDBACK = re.compile(r'agent-message from="(\w+)"')
AGENT_STOPPED = re.compile(r'Successfully stopped task: (\w+)')
AGENT_SUMMARY = re.compile(r'Task (a\w+) \(type: local_agent\) \(status: (\w+)\)')
AGENT_RESUMED = re.compile(r'"resumedAgentId":\s*"(\w+)"')
AGENT_KEYS = ('agentId', 'task-notification', 'stopped task', 'resumedAgentId', 'agent-message',
              'local_agent')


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


def running_agents(path):
    """The agentIds the transcript shows running, or None when it cannot be read."""
    running = {}
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                if not any(key in line for key in AGENT_KEYS):
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                for text in entry_texts((entry.get('message') or {}).get('content')):
                    if 'Async agent launched' in text or 'Fork started' in text:
                        for agent in AGENT_LAUNCH.findall(text):
                            running[agent] = True
                    ended = [a for a, _ in AGENT_NOTE.findall(text)]
                    for agent in ended + AGENT_HANDBACK.findall(text) + AGENT_STOPPED.findall(text):
                        if agent in running:
                            running[agent] = False
                    for agent, status in AGENT_SUMMARY.findall(text):
                        if agent in running and status != 'running':
                            running[agent] = False
                    for agent in AGENT_RESUMED.findall(text):
                        if agent in running:
                            running[agent] = True
    except OSError:
        return None
    return {agent for agent, alive in running.items() if alive}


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


def turn_inputs(path):
    """The kinds of input since the last reply ended, or None when the transcript cannot be read."""
    inputs, ended = [], False
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if entry.get('type') == 'assistant':
                    if (entry.get('message') or {}).get('stop_reason') in REPLY_ENDS:
                        ended = True
                    continue
                kind = input_kind(entry)
                if kind is None:
                    continue
                if ended:
                    inputs, ended = [], False
                inputs.append(kind)
    except OSError:
        return None
    return inputs


def agent_turn(path):
    """True only when every input since the last reply came from a notice or an agent."""
    inputs = turn_inputs(path) if path else None
    return bool(inputs) and all(kind == 'agent' for kind in inputs)


def read_turn(path):
    """(text, calls): what Claude wrote and called after the operator's last prompt.

    text is None when there is none; calls is None when the transcript cannot be read,
    otherwise each tool call's input as JSON text."""
    texts, calls = [], []
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if is_prompt(entry):
                    texts, calls = [], []
                elif entry.get('type') == 'assistant':
                    for block in (entry.get('message') or {}).get('content') or []:
                        if not isinstance(block, dict):
                            continue
                        if block.get('type') == 'text':
                            texts.append(block.get('text') or '')
                        elif block.get('type') == 'tool_use':
                            calls.append(json.dumps(block.get('input') or {}))
    except OSError:
        return None, None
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


def missing_queues(reply):
    """The queues a "No background work available:" line leaves out; None without the line."""
    found = NO_WORK.search(reply)
    if not found:
        return None
    text = reply[found.start():]
    blank = text.find('\n\n')
    text = text if blank < 0 else text[:blank]
    return [name for name, pattern in QUEUES if not pattern.search(text)]


def floor_problems(reply, real=None):
    """The reason the background count breaks the floor or the target, if any.

    real is the set of agents the transcript shows running, or None when it is unknown; a
    written count above it is refused, and the floor is judged on the lower of the two."""
    tail = open_items(reply) or reply[-TAIL:]
    found = BACKGROUND_COUNT.search(tail)
    if not found:
        return [COUNT_REASON]
    count = int(found.group(2))
    if real is not None and count > len(real):
        return [OVERSTATED_REASON.format(written=count, real=len(real))]
    if count >= TARGET:
        return []
    missing = missing_queues(tail)
    if missing == []:
        return []
    queues = '; '.join(name for name, _ in QUEUES)
    note = (' The "No background work available:" line leaves out: ' + '; '.join(missing) + '.'
            if missing else '')
    if count < FLOOR:
        return [LOW_REASON.format(queues=queues, missing=note)]
    if NEXT_BATCH.search(tail):
        return []
    return [TARGET_REASON.format(queues=queues, missing=note)]


def code_blocks(reply):
    """[(language, lines)] for each fenced code block in the reply."""
    return [(m.group(1).strip().lower(), m.group(2).strip().splitlines())
            for m in FENCE.finditer(reply)]


def runnable_blocks(reply):
    """The lines of each shell block the operator is to run: a bash, sh, shell, zsh or console
    block not labelled as an example or as output."""
    blocks = []
    for m in FENCE.finditer(reply):
        if m.group(1).strip().lower() not in SHELL_LANGS:
            continue
        lines = [line.strip() for line in m.group(2).strip().splitlines() if line.strip()]
        if not lines or EXAMPLE_COMMENT.match(lines[0]):
            continue
        before = [line for line in reply[:m.start()].splitlines() if line.strip()]
        if before and EXAMPLE_LABEL.search(before[-1]):
            continue
        blocks.append(lines)
    return blocks


def copied_and_checked(calls):
    """True when a Bash call in the turn ran wl-copy and a later `wl-paste ... | cmp` checked it."""
    commands = []
    for call in calls:
        try:
            command = json.loads(call).get('command')
        except (ValueError, AttributeError):
            continue
        if isinstance(command, str):
            commands.append(command)
    text = '\n'.join(commands)
    copies = list(WL_COPY.finditer(text))
    return bool(copies) and bool(WL_CHECK.search(text, copies[-1].end()))


def block_logged(lines):
    """True when a block to be run is wrapped in the logging wrapper (optionally followed by
    `ssh -T git@github.com` as its last line), or is a block of its own that prompts or only
    sets, unsets or changes directory for later blocks."""
    body = [line for line in lines if not line.startswith('#')]
    if not body:
        return True
    if len(body) == 1 and PROMPTS.search(body[0]):
        return True
    if all(SETTER.match(line) or PROMPTS.search(line) for line in body):
        return True
    if body[-1] == SSH and len(body) > 1:
        body = body[:-1]
    return bool(WRAPPED.match('\n'.join(body)))


def handoff_problems(reply, calls):
    """The reasons the reply breaks the SSH, copy and logging rules; calls None skips the copy
    check, which needs the turn's tool calls."""
    problems = []
    blocks = code_blocks(reply)
    ssh_block = any(lines and lines[-1].strip() == SSH for _, lines in blocks)
    if SSH.lower() in FENCE.sub('', reply).lower() and not ssh_block:
        problems.append(SSH_REASON)
    is_step = bool(STEP.search(reply))
    runnable = runnable_blocks(reply)
    gives_commands = ssh_block or bool(runnable)
    if gives_commands and calls is not None and not copied_and_checked(calls):
        problems.append(COPY_REASON)
    unlogged = [lines[0] for lines in runnable if not block_logged(lines)]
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
    missing = []
    if not (URL.search(brief) and QUOTED.search(brief)):
        missing.append('a passage quoted word for word with its URL')
    if not (OPTIONS.search(brief) and OPTION_A.search(brief) and OPTION_B.search(brief)):
        missing.append('an "Options" part with options A and B')
    if not RECOMMENDATION.search(brief):
        missing.append('a "Recommendation"')
    return missing


def decision_problems(reply):
    """The reason a decision brief in the reply lacks a part of the fixed form, if any."""
    found = DECISION.search(reply)
    if not found:
        return []
    missing = brief_missing(reply, found.start())
    return [DECISION_REASON.format(missing='; '.join(missing))] if missing else []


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


def stop_recorded(path, since):
    """True when the transcript has an "Agents stopped at threshold:" line written at or after
    since (Unix seconds), with no agent launched or resumed after it. A line with no timestamp
    counts; an unreadable transcript records nothing."""
    stopped = False
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                if 'Agents stopped at threshold' not in line and not any(k in line for k in AGENT_KEYS):
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                if entry.get('type') == 'assistant':
                    for block in (entry.get('message') or {}).get('content') or []:
                        if isinstance(block, dict) and block.get('type') == 'text' \
                                and STOPPED.search(block.get('text') or ''):
                            when = entry_time(entry)
                            stopped = stopped or when is None or when >= since
                    continue
                for text in entry_texts((entry.get('message') or {}).get('content')):
                    launched = ('Async agent launched' in text or 'Fork started' in text) \
                        and AGENT_LAUNCH.search(text)
                    if launched or AGENT_RESUMED.search(text):
                        stopped = False
    except OSError:
        return False
    return stopped


def usage_problems(path, reply, now):
    """The reason to stop the background agents at the usage threshold, if any."""
    if usage is None:
        return []
    try:
        limit = usage.threshold()
        due = usage.due_stop(usage.load(), limit, now)
    except (OSError, ValueError, TypeError, AttributeError):
        return []
    if not due or STOPPED.search(reply or ''):
        return []
    if path and stop_recorded(path, min(start for _, _, start in due)):
        return []
    record = usage.load() or {}
    figures = []
    for key, name, _ in usage.WINDOWS:
        pct, reset = record.get(f'{key}_used_percentage'), record.get(f'{key}_resets_at')
        if isinstance(pct, (int, float)):
            figures.append(f'{name} {pct:.0f}%' + (f', resets {usage.ny_time(reset, with_date=True)} New York'
                                                   if isinstance(reset, (int, float)) else ''))
    resets = [reset for _, reset, _ in due if reset is not None]
    restart = (f'for {usage.ny_time(max(resets) + 60, with_date=True)} New York, one minute after '
               f'{usage.ny_time(max(resets), with_date=True)}, the later reset of the windows at or above it'
               if resets else 'for one minute after the window resets')
    return [USAGE_REASON.format(limit=limit, windows=' and '.join(name for name, _, _ in due),
                                figures='; '.join(figures), restart=restart)]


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
    stop = usage_problems(path, reply, now)
    if not reply:
        return {'decision': 'block', 'reason': ' '.join(stop)} if stop else None
    if agent_turn(path):
        # No operator message since the last reply: the Open items section is not asked for.
        problems = []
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
        problems = floor_problems(reply, running_agents(path) if path else None)
    problems += handoff_problems(reply, calls)
    problems += decision_problems(reply)
    problems += answer_problems(reply)
    problems = stop + problems
    if not problems:
        return None
    return {'decision': 'block', 'reason': ' '.join(problems)}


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
