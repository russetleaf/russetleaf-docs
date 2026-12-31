#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code SubagentStop and Stop hook: write the session's running background work to state files.

The main session used to rewrite the status files itself each time an agent started or
finished, each rewrite a few tool calls in the operator's window. This hook writes the running
work instead, with no tool call by the agent (the operator's answer to quiet-interface decision
1, B, 2026-12-31). Claude Code gives Stop and SubagentStop hooks the parent session's work in
flight (https://code.claude.com/docs/en/hooks#stop-input and #subagentstop-input):
`background_tasks`, each entry with `id`, `type` (such as `shell`, `subagent` or `monitor`),
`status`, `description` and, for a subagent, `agent_type`; "Both arrays are present when the
task registry is reachable and are empty when nothing is in flight or scheduled", and on
SubagentStop "Both arrays are scoped to the parent session, not the subagent".

On each event whose input holds a `background_tasks` list, the hook writes:

- **~/.local/state/russetleaf/background-tasks.json:** `{"version": 1, "sessions": {<session
  id>: {"saved_at": <Unix seconds>, "event": "Stop" | "SubagentStop", "tasks": [...]}}}`, each
  task with `id`, `type`, `status`, `description` and `agent_type` only (a shell task's
  `command` is never kept, since a command line can name anything). One entry per session, so a
  second Claude Code session in the project does not erase the first's list; entries not saved
  for STALE_AFTER (6 hours) are dropped. On SubagentStop, the task whose `id` is the input's
  `agent_id` is left out, since that agent is stopping. Tasks with a final status (completed,
  failed, killed, stopped) are left out too. The status line (tools/claude_usage.py) and the
  console read this file.
- **The Running section of ~/.local/state/russetleaf/agents-status.md:** the lines under its
  `## Running` heading, up to the next heading of level 2 or higher, are replaced by a line
  saying when and from which event the list was written, and a table of the fresh sessions'
  tasks (session, type, agent type, description, ID), or "None." The rest of the file, which the
  agent writes (queued and finished agents, report links), is kept as it is. A file with no
  such heading gets the section after its first level-1 heading, or at its top; a missing file
  is created with a title and the section.

Limits: `SubagentStart` is not used (its input has only `agent_id` and `agent_type`) and a
background shell fires no start hook, so a new agent or shell appears at the next stop of the
main session or of any subagent, and finished work leaves the list the same way; the files say
how old the list is. The agents-status.md rewrite reads and replaces the whole file, so an edit
the agent makes to it in the same instant can be lost (each write is atomic, so the file is
never torn). The hook prints nothing and always exits 0: a problem here never blocks a stop.

Configured in .claude/settings.json for Stop and SubagentStop.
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
STALE_AFTER = 6 * 3600
FINAL = {'completed', 'failed', 'killed', 'stopped'}
KEPT = ('id', 'type', 'status', 'description', 'agent_type')
RUNNING = re.compile(r'^##\s+Running\b', re.IGNORECASE)
# The end of the Running section: the next heading of level 1 or 2.
SECTION_END = re.compile(r'^#{1,2}\s')
TITLE = re.compile(r'^#\s')


def state_dir():
    """~/.local/state/russetleaf, read from XDG_STATE_HOME on each call."""
    return Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'


def running_tasks(data):
    """The input's tasks in flight, with the kept fields only, or None without a list. On
    SubagentStop the stopping agent's own task is left out."""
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


def write_atomic(path, text):
    """Write text to path through a temporary file in the same folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)


def update_tasks(data, tasks, now):
    """Save this session's tasks into background-tasks.json; return the fresh sessions."""
    path = state_dir() / TASKS_FILE
    try:
        saved = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        saved = None
    sessions = saved.get('sessions') if isinstance(saved, dict) else None
    sessions = {key: value for key, value in (sessions if isinstance(sessions, dict) else {}).items()
                if isinstance(value, dict) and isinstance(value.get('saved_at'), (int, float))
                and now - value['saved_at'] <= STALE_AFTER}
    sessions[str(data.get('session_id') or 'unknown')] = {
        'saved_at': now, 'event': str(data.get('hook_event_name') or ''), 'tasks': tasks}
    write_atomic(path, json.dumps({'version': 1, 'sessions': sessions}, indent=2) + '\n')
    return sessions


def cell(text):
    """Text safe for one Markdown table cell."""
    return ' '.join(str(text).replace('|', '\\|').split()) or '-'


def running_section(sessions, event, now):
    """The Running section's body lines."""
    stamp = datetime.fromtimestamp(now, NEW_YORK).strftime('%Y-%m-%d %H:%M')
    lines = ['', f'Written by `tools/claude_tasks_hook.py` at {stamp} New York, from the {event or "stop"} '
                 'hook; work started since appears at the next stop.', '']
    rows = [(session[:8], task) for session, entry in sorted(sessions.items())
            for task in entry.get('tasks') or []]
    if not rows:
        return lines + ['None.', '']
    lines += ['| Session | Type | Agent type | Description | ID |', '| :- | :- | :- | :- | :- |']
    lines += [f'| {cell(session)} | {cell(task.get("type", ""))} | {cell(task.get("agent_type", ""))} | '
              f'{cell(task.get("description", ""))} | {cell(task.get("id", ""))} |' for session, task in rows]
    return lines + ['']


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
    """Write both files for one hook input; nothing without a `background_tasks` list."""
    tasks = running_tasks(data)
    if tasks is None:
        return
    sessions = update_tasks(data, tasks, now)
    update_status(sessions, str(data.get('hook_event_name') or ''), now)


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
