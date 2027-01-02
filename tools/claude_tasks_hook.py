#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code stop and permission hook: write the session's background work, and what needs the operator, to state files.

The main session used to rewrite the status files itself each time an agent started or
finished, each rewrite a few tool calls in the operator's window. This hook writes the running
work instead, with no tool call by the agent (the operator's answer to quiet-interface decision
1, B, 2026-12-31), and marks each agent that needs the operator or ended with an error, for the
console's pane 4 (improvement I1-237). Claude Code gives Stop and SubagentStop hooks the parent
session's work in flight (https://code.claude.com/docs/en/hooks#stop-input and
#subagentstop-input): `background_tasks`, each entry with `id`, `type` (such as `shell`,
`subagent` or `monitor`), `status`, `description` and, for a subagent, `agent_type`; "Both
arrays are present when the task registry is reachable and are empty when nothing is in flight
or scheduled", and on SubagentStop "Both arrays are scoped to the parent session, not the
subagent".

Where "needs you" comes from. The hooks reference and the subagents page, read 2026-12-31:

- https://code.claude.com/docs/en/sub-agents#tools-permissions-and-results-of-background-subagents:
  "When a background subagent reaches a tool call that needs permission, Claude Code surfaces
  the prompt in your main session and names the subagent that is asking. Approve to let the
  subagent continue, or press Esc to deny that one tool call without stopping the subagent."
- https://code.claude.com/docs/en/hooks#permissionrequest-input: "PermissionRequest hooks run
  only when Claude Code is about to ask you for permission, or when it would otherwise
  auto-deny a call that can't prompt."
- https://code.claude.com/docs/en/hooks#permissiondenied: "Runs when the auto mode classifier
  denies a tool call." and "The hook doesn't run when you deny a permission dialog, when a
  `PreToolUse` hook blocks a call, or when a `deny` rule matches."
- https://code.claude.com/docs/en/hooks#common-input-fields: `agent_id` is the "Unique
  identifier for the subagent or in-process teammate the hook fires in."
- https://code.claude.com/docs/en/hooks#hook-locations: "When a subagent calls a tool, tool
  events such as `PreToolUse` and `PostToolUse` fire the same configured hooks as in the main
  conversation, and the input carries the `agent_id` and `agent_type` common input fields that
  identify the subagent."
- https://code.claude.com/docs/en/sub-agents#api-errors-in-subagents: a background subagent
  whose run ends on an API error: "**Background**: the subagent is marked failed, and when it
  ends, Claude receives a message that names the API error and includes the subagent's last
  output." This is the documented path to `error`: the task's `failed` status in a
  `background_tasks` list.
- https://code.claude.com/docs/en/hooks#stopfailure: "Runs instead of Stop when the turn ends
  due to an API error", with `error`, the "Error type: `rate_limit`, `authentication_failed`, ...
  or `unknown`". This describes the turn of the session; neither page says that StopFailure
  fires inside a subagent with its `agent_id`, so the subagent StopFailure path below is
  unconfirmed. It is kept (review of pull request #1129, 2026-12-31): it acts only on an input
  that carries an `agent_id`, so if Claude Code never sends one it never runs, and if it does,
  the error shows at once instead of at the next stop.

The Notification hook was not chosen: its `agent_needs_input` type fires for "A background
session" (a separate session, not a subagent) and only "while agent view is open in a
terminal", and its input names no agent. So the hook marks an agent `needs_you` from two hook
inputs that carry the agent's `agent_id`: a PermissionRequest (the agent is waiting on a prompt
in the operator's window) and a PermissionDenied (auto mode refused one of its calls, which by
AGENTS.md ("Never route around a refusal") the agent brings to the operator). It marks an agent
`error` from a task whose status is `failed` or `killed` (the documented path), and from a
StopFailure whose input carries the agent's `agent_id` (unconfirmed, see above).
No marker is written by an agent: an agent does not know its own `agent_id`, and an agent that
stops for a decision or a push needing SSH says so in its report, which the main session puts
in `open-items.md` (the console's pane 5). A refusal by a PreToolUse hook (the guard hook) or a
deny rule fires no PermissionDenied, so it is not marked either; the agent reports it.

The marker files, written and removed by this hook only: ~/.local/state/russetleaf/needs-you/
<agent id>.json, `{"session_id": ..., "agent_type": ..., "waiting": {"reason", "since"},
"refused": {"reason", "since"}}`, either key absent. A PermissionRequest in a subagent writes
`waiting`; the agent's next PostToolUse or PostToolUseFailure removes it (the prompt was
answered and the call ran or failed; a call denied with Esc clears at the agent's next call). A
PermissionDenied in a subagent writes `refused`, kept until the agent stops. The agent's
SubagentStop or StopFailure removes the file (with or without a `background_tasks` list), and a file older than STALE_AFTER is removed at any stop. The
main session's own prompts (no `agent_id`) are not marked: they are in the operator's window.

On each event, the hook writes:

- **~/.local/state/russetleaf/background-tasks.json,** the contract the console reads
  (tools/claude_console.py, pane 4): `{"version": 2, "sessions": {<session id>: {"saved_at":
  <Unix seconds>, "event": <hook event name>, "tasks": [...], "recent": [...], "ended_first":
  {...}}}}`. Each task has
  `id`, `type`, `status`, `description` and `agent_type` (each only when given; a shell task's
  `command` is never kept, since a command line can name anything), and always `attention`
  (null, "needs_you" or "error") and `attention_reason` (null or short text built by this hook
  from fixed words, the tool's name and the error type, never a command line or the agent's
  text, at most REASON_MAX characters). Tasks with a final status (completed, failed, killed,
  stopped) are left out, and on SubagentStop so is the stopping agent. `recent` holds, for
  RECENT_FOR (60 minutes) after `ended_at`, the tasks that ended with `attention` "error" (status
  failed or killed, or a StopFailure in the agent) and the agents that stopped while marked
  "needs_you" (the marker's reason), each with the task's fields and `ended_at`; one entry per
  `id`, the oldest kept. `ended_at` is the time the task was first seen ended, not the last time
  a list still held it: `ended_first` maps each such `id` to that time, kept for as long as each
  `background_tasks` list holds the task, whatever its age, and, once a list no longer holds
  it, only until STALE_AFTER after that first `ended_at` (an id first seen ended more than
  STALE_AFTER ago goes as soon as a list leaves it out), so a failed task that later lists still hold neither restarts its 60 minutes
  nor returns to `recent` once they are over (review of pull request #1129, 2026-12-31). The one
  exception is a session whose entry is dropped (below): its `ended_first` goes with it. `saved_at` is when `tasks` was last read from a `background_tasks`
  list; a PermissionRequest, PermissionDenied or StopFailure rewrites only the attention fields,
  adding a subagent task with the input's `agent_id` and `agent_type` when the list does not
  hold it yet (and the session's entry, with `saved_at` set, when there is none). One entry per
  session, so a second Claude Code session in the project does not erase the first's list;
  entries not saved for STALE_AFTER (6 hours) are dropped. The status line (tools/claude_usage.py)
  reads `tasks` too.
- **The Running section of ~/.local/state/russetleaf/agents-status.md:** the lines under its
  `## Running` heading, up to the next heading of level 2 or higher, are replaced by a line
  saying when and from which event the list was written, a table of the fresh sessions' tasks
  (session, type, agent type, description, attention, ID), or "None.", and a table of the
  `recent` entries when there are any. The rest of the file, which the agent writes (queued and
  finished agents, report links), is kept as it is. A file with no such heading gets the
  section after its first level-1 heading, or at its top; a missing file is created with a title
  and the section.

Limits: `SubagentStart` is not used (its input has only `agent_id` and `agent_type`) and a
background shell fires no start hook, so a new agent or shell appears at the next stop of the
main session or of any subagent, or at its first permission event, and finished work leaves the
list the same way; the files say how old the list is. A failed or killed task is seen only when
a `background_tasks` list still holds it; the reference documents no list of statuses. The
agents-status.md rewrite reads and replaces the whole file, so an edit the agent makes to it in
the same instant can be lost, and two hooks running at once can lose one's change (each write is
atomic, so no file is ever torn). The hook prints nothing and always exits 0: a problem here
never blocks a stop or a tool call. On PostToolUse and PostToolUseFailure, which fire on every
tool call, it reads nothing but the input unless the input names an agent with a marker file.

Configured in .claude/settings.json for Stop and SubagentStop, and, with `"async": true` so that
no tool call waits on it, for PermissionRequest, PermissionDenied, PostToolUse,
PostToolUseFailure and StopFailure.
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo('America/New_York')
TASKS_FILE = 'background-tasks.json'
STATUS_FILE = 'agents-status.md'
NEEDS_DIR = 'needs-you'
VERSION = 2
STALE_AFTER = 6 * 3600
RECENT_FOR = 60 * 60
REASON_MAX = 80
FINAL = {'completed', 'failed', 'killed', 'stopped'}
ENDED_IN_ERROR = {'failed', 'killed'}
KEPT = ('id', 'type', 'status', 'description', 'agent_type')
NEEDS_YOU, ERROR = 'needs_you', 'error'
RUNNING = re.compile(r'^##\s+Running\b', re.IGNORECASE)
# The end of the Running section: the next heading of level 1 or 2.
SECTION_END = re.compile(r'^#{1,2}\s')
TITLE = re.compile(r'^#\s')
# A tool name, an error type or an agent ID as it may appear in a reason or a file name.
WORD = re.compile(r'[^A-Za-z0-9_.:-]')


def state_dir():
    """~/.local/state/russetleaf, read from XDG_STATE_HOME on each call."""
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'


def word(value, default):
    """A name reduced to letters, digits and _.:-, at most 40 characters, or default."""
    return WORD.sub('', str(value or ''))[:40] or default


def reason(text):
    """Short text for attention_reason: one line, at most REASON_MAX characters."""
    return ' '.join(str(text).split())[:REASON_MAX]


def marker_path(agent_id):
    """The marker file of one agent."""
    return state_dir() / NEEDS_DIR / f'{word(agent_id, "unknown")}.json'


def read_marker(agent_id):
    """One agent's marker, or {} when it has none."""
    try:
        marker = json.loads(marker_path(agent_id).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return marker if isinstance(marker, dict) else {}


def marker_attention(marker):
    """(attention, reason) from a marker: a waiting prompt first, then a refusal."""
    for key in ('waiting', 'refused'):
        flag = marker.get(key)
        if isinstance(flag, dict) and flag.get('reason'):
            return NEEDS_YOU, reason(flag['reason'])
    return None, None


def running_tasks(data):
    """The input's tasks in flight, with the kept fields only and no attention yet, or None
    without a list. On SubagentStop the stopping agent's own task is left out."""
    tasks = data.get('background_tasks')
    if not isinstance(tasks, list):
        return None
    stopping = data.get('agent_id') if data.get('hook_event_name') == 'SubagentStop' else None
    kept = []
    for task in tasks:
        if not isinstance(task, dict) or str(task.get('status') or '').lower() in FINAL:
            continue
        if stopping and str(task.get('id')) == str(stopping):
            continue
        kept.append({key: str(task[key]) for key in KEPT if task.get(key) is not None})
    return kept


def ended_in_error(data, now):
    """Recent entries for the input's tasks whose status is failed or killed."""
    tasks = data.get('background_tasks')
    entries = []
    for task in tasks if isinstance(tasks, list) else []:
        status = str(task.get('status') or '').lower() if isinstance(task, dict) else ''
        if status in ENDED_IN_ERROR:
            entry = {key: str(task[key]) for key in KEPT if task.get(key) is not None}
            entries.append(dict(entry, attention=ERROR, attention_reason=f'ended {status}', ended_at=now))
    return entries


def with_attention(tasks):
    """Each task with `attention` and `attention_reason` from its marker file (both null without)."""
    marked = []
    for task in tasks:
        attention, why = marker_attention(read_marker(task.get('id'))) if task.get('id') else (None, None)
        marked.append(dict({key: value for key, value in task.items()
                            if key not in ('attention', 'attention_reason')},
                           attention=attention, attention_reason=why))
    return marked


def write_atomic(path, text):
    """Write text to path through a temporary file in the same folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)


def read_sessions(now):
    """The saved sessions, with stale and malformed entries dropped."""
    try:
        saved = json.loads((state_dir() / TASKS_FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        saved = None
    sessions = saved.get('sessions') if isinstance(saved, dict) else None
    return {key: value for key, value in (sessions if isinstance(sessions, dict) else {}).items()
            if isinstance(value, dict) and isinstance(value.get('saved_at'), (int, float))
            and now - value['saved_at'] <= STALE_AFTER}


def listed_ids(data):
    """The ids of every task the input's `background_tasks` list holds, whatever its status, or
    None without a list."""
    tasks = data.get('background_tasks')
    if not isinstance(tasks, list):
        return None
    return {str(task.get('id')) for task in tasks if isinstance(task, dict) and task.get('id') is not None}


def first_ended(old_first, new, now, listed=None):
    """(first, entries): the first `ended_at` seen for each id and the new entries with that
    time, so that a failed task a later list still holds keeps the time it was first seen ended,
    even after its entry has left `recent`. An id is kept while `listed` (the ids of the input's
    list) holds it, whatever its age; one the list no longer holds is kept only until STALE_AFTER
    after its first `ended_at` (so at once dropped when that is already past); and
    without a list (`listed` None) every id is kept, since nothing shows it has left."""
    first = {str(key): value for key, value in (old_first if isinstance(old_first, dict) else {}).items()
             if isinstance(value, (int, float))
             and (listed is None or str(key) in listed or now - value <= STALE_AFTER)}
    entries = []
    for entry in new:
        key = str(entry.get('id'))
        if key in first:
            entry = dict(entry, ended_at=min(first[key], entry['ended_at']))
        else:
            first[key] = entry['ended_at']
        entries.append(entry)
    return first, entries


def merge_recent(old, new, now):
    """The recent entries younger than RECENT_FOR, one per id (the oldest, the time it was first
    seen ended), newest first."""
    by_id = {}
    for entry in list(old if isinstance(old, list) else []) + list(new):
        if not isinstance(entry, dict) or not isinstance(entry.get('ended_at'), (int, float)):
            continue
        if now - entry['ended_at'] > RECENT_FOR:
            continue
        key = str(entry.get('id'))
        if key not in by_id or entry['ended_at'] < by_id[key]['ended_at']:
            by_id[key] = entry
    return sorted(by_id.values(), key=lambda entry: -entry['ended_at'])


def write_sessions(sessions):
    """Write background-tasks.json."""
    write_atomic(state_dir() / TASKS_FILE, json.dumps({'version': VERSION, 'sessions': sessions}, indent=2) + '\n')


def session_key(data):
    return str(data.get('session_id') or 'unknown')


def update_tasks(data, tasks, recent, now):
    """Save this session's tasks and recent entries into background-tasks.json; return the
    fresh sessions."""
    sessions = read_sessions(now)
    key = session_key(data)
    old = sessions.get(key, {})
    first, recent = first_ended(old.get('ended_first'), recent, now, listed_ids(data))
    sessions[key] = {'saved_at': now, 'event': str(data.get('hook_event_name') or ''),
                     'tasks': with_attention(tasks), 'recent': merge_recent(old.get('recent'), recent, now),
                     'ended_first': first}
    write_sessions(sessions)
    return sessions


def refresh_attention(data, now, recent=()):
    """Rewrite the attention fields of this session's saved tasks (adding the input's agent when
    the list does not hold it) and add recent entries; return the fresh sessions."""
    sessions = read_sessions(now)
    key = session_key(data)
    entry = sessions.get(key) or {'saved_at': now, 'event': str(data.get('hook_event_name') or ''), 'tasks': []}
    tasks = [task for task in entry.get('tasks') or [] if isinstance(task, dict)]
    agent = data.get('agent_id')
    ended = {str(item.get('id')) for item in recent}
    if agent and str(agent) not in ended and not any(str(task.get('id')) == str(agent) for task in tasks):
        tasks.append({key: str(value) for key, value in (('id', agent), ('type', 'subagent'), ('status', 'running'),
                                                         ('agent_type', data.get('agent_type'))) if value})
    tasks = [task for task in tasks if str(task.get('id')) not in ended]
    first, recent = first_ended(entry.get('ended_first'), recent, now, listed_ids(data))
    entry = dict(entry, tasks=with_attention(tasks), recent=merge_recent(entry.get('recent'), recent, now),
                 ended_first=first)
    sessions[key] = entry
    write_sessions(sessions)
    return sessions


def set_flag(data, key, text, now):
    """Write one flag into the input's agent's marker file."""
    agent = data.get('agent_id')
    marker = read_marker(agent)
    marker.update({'session_id': session_key(data), key: {'reason': reason(text), 'since': now}})
    if data.get('agent_type'):
        marker['agent_type'] = str(data['agent_type'])
    write_atomic(marker_path(agent), json.dumps(marker, indent=2) + '\n')


def clear_waiting(agent):
    """Remove the waiting flag from an agent's marker; True when there was one."""
    path = marker_path(agent)
    if not path.exists():
        return False
    marker = read_marker(agent)
    if 'waiting' not in marker:
        return False
    marker.pop('waiting')
    if marker.get('refused'):
        write_atomic(path, json.dumps(marker, indent=2) + '\n')
    else:
        path.unlink(missing_ok=True)
    return True


def stopped_agent(data, now):
    """On SubagentStop: the recent entry for a stopping agent marked needs_you (or none), and
    its marker file removed."""
    agent = data.get('agent_id')
    marker = read_marker(agent)
    marker_path(agent).unlink(missing_ok=True)
    attention, why = marker_attention(marker)
    if not attention:
        return []
    entry = {'id': str(agent), 'type': 'subagent', 'status': 'stopped'}
    if data.get('agent_type') or marker.get('agent_type'):
        entry['agent_type'] = str(data.get('agent_type') or marker.get('agent_type'))
    for task in data.get('background_tasks') or []:
        if isinstance(task, dict) and str(task.get('id')) == str(agent) and task.get('description') is not None:
            entry['description'] = str(task['description'])
    return [dict(entry, attention=attention, attention_reason=why, ended_at=now)]


def prune_markers(now):
    """Remove marker files older than STALE_AFTER."""
    folder = state_dir() / NEEDS_DIR
    for path in folder.glob('*.json') if folder.is_dir() else []:
        try:
            if now - path.stat().st_mtime > STALE_AFTER:
                path.unlink(missing_ok=True)
        except OSError:
            continue


def cell(text):
    """Text safe for one Markdown table cell."""
    return ' '.join(str(text).replace('|', '\\|').split()) or '-'


def attention_cell(task):
    """The Attention column: "needs you: <reason>", "error: <reason>" or '-'."""
    attention = task.get('attention')
    if not attention:
        return '-'
    label = 'needs you' if attention == NEEDS_YOU else str(attention)
    return f'{label}: {task["attention_reason"]}' if task.get('attention_reason') else label


def running_section(sessions, event, now):
    """The Running section's body lines."""
    stamp = datetime.fromtimestamp(now, NEW_YORK).strftime('%Y-%m-%d %H:%M')
    lines = ['', f'Written by `tools/claude_tasks_hook.py` at {stamp} New York, from the {event or "stop"} '
                 'hook; work started since appears at the next stop.', '']
    rows = [(session[:8], task) for session, entry in sorted(sessions.items())
            for task in entry.get('tasks') or []]
    recent = [(session[:8], item) for session, entry in sorted(sessions.items())
              for item in entry.get('recent') or [] if isinstance(item, dict)]
    if not rows:
        lines += ['None.', '']
    else:
        lines += ['| Session | Type | Agent type | Description | Attention | ID |', '| :- | :- | :- | :- | :- | :- |']
        lines += [f'| {cell(session)} | {cell(task.get("type", ""))} | {cell(task.get("agent_type", ""))} | '
                  f'{cell(task.get("description", ""))} | {cell(attention_cell(task))} | {cell(task.get("id", ""))} |'
                  for session, task in rows]
        lines += ['']
    if recent:
        lines += ['Ended in the last 60 minutes needing attention:', '',
                  '| Session | Ended | Agent type | Description | Attention | ID |', '| :- | :- | :- | :- | :- | :- |']
        lines += [f'| {cell(session)} | {datetime.fromtimestamp(item["ended_at"], NEW_YORK).strftime("%H:%M")} | '
                  f'{cell(item.get("agent_type", ""))} | {cell(item.get("description", ""))} | '
                  f'{cell(attention_cell(item))} | {cell(item.get("id", ""))} |' for session, item in recent]
        lines += ['']
    return lines


def replace_section(text, body):
    """The status file's text with its Running section's body replaced (or the section added)."""
    lines = text.splitlines()
    for start, line in enumerate(lines):
        if RUNNING.match(line):
            end = start + 1
            while end < len(lines) and not SECTION_END.match(lines[end]):
                end += 1
            return '\n'.join(lines[:start + 1] + body + lines[end:]).rstrip('\n') + '\n'
    section = ['## Running'] + body
    at = next((n + 1 for n, line in enumerate(lines) if TITLE.match(line)), 0)
    head, rest = lines[:at] + ([''] if at else []), lines[at:]
    while rest and not rest[0].strip():
        rest = rest[1:]
    return '\n'.join(head + section + rest).rstrip('\n') + '\n'


def update_status(sessions, event, now):
    """Rewrite the Running section of agents-status.md."""
    path = state_dir() / STATUS_FILE
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        text = '# Agents status\n'
    write_atomic(path, replace_section(text, running_section(sessions, event, now)))


def handle(data, now):
    """Write the files for one hook input."""
    event = str(data.get('hook_event_name') or '')
    agent = data.get('agent_id')
    if event in ('PostToolUse', 'PostToolUseFailure'):
        if agent and clear_waiting(agent):
            update_status(refresh_attention(data, now), event, now)
        return
    if event in ('PermissionRequest', 'PermissionDenied', 'StopFailure'):
        if not agent:
            return
        recent = []
        if event == 'PermissionRequest':
            set_flag(data, 'waiting', f'waiting for a permission prompt: {word(data.get("tool_name"), "a tool")}', now)
        elif event == 'PermissionDenied':
            set_flag(data, 'refused', f'auto mode refused a {word(data.get("tool_name"), "tool")} call', now)
        else:
            marker_path(agent).unlink(missing_ok=True)
            entry = {'id': str(agent), 'type': 'subagent', 'status': 'failed'}
            if data.get('agent_type'):
                entry['agent_type'] = str(data['agent_type'])
            recent = [dict(entry, attention=ERROR, attention_reason=f'API error: {word(data.get("error"), "unknown")}',
                           ended_at=now)]
        update_status(refresh_attention(data, now, recent), event, now)
        return
    tasks = running_tasks(data)
    stopping = stopped_agent(data, now) if event == 'SubagentStop' and agent else []
    if tasks is None:
        if stopping:
            update_status(refresh_attention(dict(data, agent_id=None), now, stopping), event, now)
        return
    recent = ended_in_error(data, now) + stopping
    prune_markers(now)
    update_status(update_tasks(data, tasks, recent, now), event, now)


def main():
    try:
        data = json.load(sys.stdin)
        if isinstance(data, dict):
            handle(data, time.time())
    except Exception:  # noqa: BLE001 - bookkeeping only, never a block
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
