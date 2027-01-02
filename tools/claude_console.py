#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""The panes of the operator's tmux console (scripts/workstation/rl-console.sh).

The console keeps the conversation apart from the background work: Claude Code runs in pane 1,
and this tool draws the other four from the session transcript and the state files in
~/.local/state/russetleaf/ (quiet-interface decisions 1, 2 and 4, answered 2026-12-31). It makes
no Claude call and reads no credential. It writes to its terminal, and only the notifier (agents
--notify and notify, below) writes a file, console-notified.json, and starts processes: tmux
-L rl-console list-panes (the console's own tmux server), ssh -O check and notify-send, each
with a 3-second timeout. Otherwise it starts no process of its own; pane 3 calls claude_usage.status_line() and claude_usage.current_presence(),
which read the usage record, its history, presence.toml and presence-override. current_presence()
is called with no transcript, so tools/claude_presence.py's idle check returns before its one
command (`gdbus call --session ... org.gnome.Mutter.IdleMonitor.GetIdletime`, 3-second timeout,
run only inside working hours and only when a transcript shows the operator's last message 30
minutes old or more); a change to that module that reads a transcript by default would make pane
3 run it, every 2 seconds under `watch`.

Subcommands:

  conversation  Pane 2. The operator's messages and the replies that end them, from the
                session transcript, skipping tool calls, task notices and turns started only by
                agents. Turns are classified as tools/claude_open_items_hook.py does (its
                input_kind() and REPLY_ENDS): a turn is every input since the last reply ended,
                and it is the operator's when any of those inputs is an operator message, so a
                task notice arriving in the middle of the operator's turn does not hide its
                reply. A reply is the text of an assistant message whose stop reason is end_turn
                or stop_sequence; a reply sent back by a Stop hook and written again, with no new
                input in between, belongs to the same turn and shows both parts.
                Times are New York time. With --follow it keeps reading the transcript as it
                grows, once a second. The transcript is
                ~/.claude/projects/<repo path, each character other than a letter or digit
                written as "-">/<session id>.jsonl: --session names the session (the launcher
                passes the id it gave Claude Code with --session-id), --transcript names the
                file, and without either the newest transcript of the repo is used, looked for
                again every 10 seconds.
  decisions     Pane 3 (under `watch`). First the status line's usage and pace line
                (claude_usage.status_line()) and the runs waiting for a deployment approval saved
                by the open-items hook in waiting-runs.json, with how long each has waited, so
                they never fall off the bottom of the pane; then the Decisions section of
                open-items.md: its first 15 ranked items, each cut to two lines of the pane when
                they all fit, otherwise as many as fit the pane's height (LINES, from watch), one
                line each, under a heading "Decisions: first N of M shown".
  agents        Pane 4 (under `watch -c`). The background work Claude Code reported to the hooks,
                from background-tasks.json, written by tools/claude_tasks_hook.py on Stop and
                SubagentStop in the form {"version": 1 | 2, "sessions": {<session id>:
                {"saved_at": <Unix seconds>, "event": ..., "tasks": [...], "recent": [...]}}}: one
                line per task (type, agent type, state, description), grouped by session when
                more than one session is listed, and how old the list is (the newest saved_at).
                Version 2 (the contract with the hook, I1-237) gives each task "attention": null,
                "needs_you" or "error" and "attention_reason" (short text, never a command line),
                and each session "recent": the tasks that ended failed or killed in the last 60
                minutes, each with "attention": "error", and the agents that stopped while
                marked "needs_you", shown as on a task (and "ended_at" when the hook gives it;
                a recent task older than RECENT_SECONDS by it is left out, and one with no
                attention shows as finished). The lines are sorted needs you first, then error,
                then running; a needs-you or error line starts with ">" and its label in capitals,
                its reason on the next line, and with --ansi it is in bold reverse video (needs
                you) or bold (error), which watch -c shows. A version 1 file shows its tasks as
                running, since it has no attention. The file keeps no scheduled wakeups, so the
                pane shows none. "no data yet" when the file is missing or not in that form
                (until the hook is installed and has run).
  openitems     Pane 5. The whole of open-items.md in a scrollable viewer that reloads the file
                when it changes and keeps the scroll position: arrow keys, j and k, Page Up and
                Page Down, space and b, g and G (top and end), and the mouse wheel; q or Ctrl+C
                quits with exit code 0. tmux's prefix + z zooms the pane to the full window. With
                --once, or when the output is not a terminal, it prints the file once.

  notify        The desktop notifications of I1-238, after kmux's alerts, which skip "the alert
                when the work is already on your screen" (https://kiro.dev/blog/kmux-and-themes/).
                Pane 4 runs the check after each drawing (agents --notify, every 5 seconds), so
                it lives and ends with the console and needs no process of its own. One check
                reads four events: a usage stop (a window whose reading calls for it, by
                claude_usage.should_stop(), the same rule as the stop itself); the SSH connection
                closing (the connection-sharing master for git@github.com, which the workstation's
                ssh_config keeps with ControlMaster, was running at the last check and is not now,
                by `ssh -O check`, which "check[s] that the master process is running" (ssh(1))
                and opens no connection); a new first item in open-items.md's Decisions section
                (compared by decision_key(): the item's marker and the first 80 characters of
                its text with every duration, such as "5 min" or "2 h", removed, so an edit to
                its estimate or waited time is not new, and a new item under a reused marker
                is); and a task in
                background-tasks.json (version 2) newly marked needs_you, in flight or in
                "recent". Each new event sends one notify-send notification (critical for a usage
                stop, normal otherwise: the SSH master also ends 10 minutes after every burst of
                pushes, and the console cannot see whether a push waits), only when pane 1
                ("1 claude") is not the active
                pane of the work window, that window is not the current one, or no client is
                attached; an event while pane 1 is on screen is recorded and not sent. What was
                seen is saved in console-notified.json, so each event notifies once; on the first
                check (no saved state) nothing is sent and the state is recorded. tmux gives its
                panes the environment of the shell that started the tmux server, so when that held
                no DBUS_SESSION_BUS_ADDRESS, notify-send is given the user's session bus,
                unix:path=$XDG_RUNTIME_DIR/bus (/run/user/<uid>/bus). `notify` runs one check and
                exits 1 when a notification could not be sent; `notify --test` sends a test
                notification at once, whatever pane is active.

Exit codes: 0 (also when pane 5 is quit with q or Ctrl+C), 1 when notify cannot send a
notification, 130 when another pane is stopped with Ctrl+C, or 2 for a bad option (argparse).
"""
import argparse
import curses
import json
import os
import re
import shutil
import sys
import textwrap
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = str(Path(__file__).resolve().parent)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

try:
    import claude_usage as usage
except ImportError:  # The pace line is left out without its module.
    usage = None
try:
    import claude_open_items_hook as hook
except ImportError:  # Without the hook, every prompt counts as the operator's.
    hook = None

NEW_YORK = ZoneInfo('America/New_York')
STATE_DIR = Path(os.environ.get('XDG_STATE_HOME') or Path.home() / '.local' / 'state') / 'russetleaf'
PROJECTS_DIR = Path.home() / '.claude' / 'projects'
DEFAULT_REPO = Path.home() / 'GitHub' / 'russetleaf-docs'
NO_DATA = 'no data yet'

# conversation
POLL_SECONDS = 1.0
FIND_SECONDS = 10.0
HISTORY_BYTES = 4 << 20  # how much of the transcript's end is read at start
HISTORY_MESSAGES = 10
REMINDER = re.compile(r'<system-reminder>.*?</system-reminder>', re.DOTALL)

# decisions
DECISIONS_SECTION = re.compile(r'^##\s+Decisions\b', re.IGNORECASE)
NEXT_H2 = re.compile(r'^##\s')
ITEM = re.compile(r'^\s*(\d+[a-z0-9]*[.)]|[-*+])\s')
MAX_DECISIONS = 15

# agents: tasks that ended in an error stay listed this long (background-tasks.json version 2)
RECENT_SECONDS = 3600


# Shared ---------------------------------------------------------------------------------------

def ny_clock(seconds, with_date=False):
    """A Unix time as New York time, "14:05" or "2026-12-31 14:05"."""
    fmt = '%Y-%m-%d %H:%M' if with_date else '%H:%M'
    return datetime.fromtimestamp(seconds, NEW_YORK).strftime(fmt)


def age_text(seconds):
    """An age as "40 s", "12 min" or "3 h"."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f'{seconds} s'
    if seconds < 2 * 3600:
        return f'{seconds // 60} min'
    return f'{seconds // 3600} h'


def stamp_seconds(value):
    """Unix seconds from a number or an ISO 8601 time, or None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp()
        except ValueError:
            return None
    return None


def read_json(path):
    """The file's JSON, or None when it is missing or not JSON."""
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def width():
    """The pane's width in columns (watch passes COLUMNS)."""
    return max(20, shutil.get_terminal_size((100, 30)).columns)


def height():
    """The pane's height in rows (watch passes LINES; watch -t shows no heading of its own)."""
    return max(5, shutil.get_terminal_size((100, 30)).lines)


def shorten(text, limit):
    """Text on one line, cut to limit characters with "…"."""
    text = ' '.join(str(text).split())
    return text if len(text) <= limit else text[:max(1, limit - 1)] + '…'


# conversation ---------------------------------------------------------------------------------

def project_dir(repo):
    """Claude Code's folder for a repo's transcripts."""
    return PROJECTS_DIR / re.sub(r'[^A-Za-z0-9]', '-', str(Path(repo).expanduser().resolve()))


def newest_transcript(folder):
    """The most recently written top-level transcript in the folder, or None."""
    try:
        found = [p for p in Path(folder).glob('*.jsonl') if p.is_file()]
    except OSError:
        return None
    return max(found, key=lambda p: p.stat().st_mtime, default=None)


def kind_of(entry):
    """'operator' or 'agent' for an input to a turn, otherwise None (the hook's input_kind())."""
    if hook is not None:
        return hook.input_kind(entry)
    if entry.get('type') != 'user' or entry.get('isMeta') is True:
        return None
    content = (entry.get('message') or {}).get('content')
    if isinstance(content, str):
        return 'operator'
    if isinstance(content, list) and any(isinstance(b, dict) and b.get('type') == 'text' for b in content):
        return 'operator'
    return None


def content_text(content):
    """The text blocks of a message's content, joined, with system reminders removed."""
    if isinstance(content, str):
        parts = [content]
    elif isinstance(content, list):
        parts = [b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text']
    else:
        parts = []
    return REMINDER.sub('', '\n'.join(p for p in parts if isinstance(p, str))).strip()


REPLY_ENDS = getattr(hook, 'REPLY_ENDS', None) or {'end_turn', 'stop_sequence'}


class Conversation:
    """Turns transcript entries into the conversation pane's messages.

    A turn is every input since the last reply ended (the open-items hook's turn_inputs(), read
    forward); it is the operator's when any of its inputs is the operator's (the reverse of the
    hook's agent_turn()). A reply that ends with no input after it leaves the turn open, so a
    reply sent back by a Stop hook and written again counts in the same turn."""

    def __init__(self):
        self.operator_turn = False  # an operator input seen in this turn
        self.ended = True  # a reply ended and no input came since (or nothing read yet)

    def feed(self, entry):
        """A message ('operator' or 'reply', Unix time or None, text) for an entry, or None."""
        if not isinstance(entry, dict):
            return None
        kind = kind_of(entry)
        when = stamp_seconds(entry.get('timestamp'))
        if kind is not None:
            if self.ended:  # the first input after a reply starts a new turn
                self.operator_turn, self.ended = False, False
            if kind == 'operator':
                self.operator_turn = True
                text = content_text((entry.get('message') or {}).get('content'))
                return ('operator', when, text) if text else None
            return None
        if entry.get('type') != 'assistant':
            return None
        message = entry.get('message') or {}
        if message.get('stop_reason') not in REPLY_ENDS:
            return None
        self.ended = True
        if not self.operator_turn:
            return None
        text = content_text(message.get('content'))
        return ('reply', when, text) if text else None


def format_message(message):
    """A message as a heading line and its text."""
    who, when, text = message
    clock = ny_clock(when) if when is not None else '--:--'
    label = 'operator' if who == 'operator' else 'reply'
    return f'── {clock} {label} ' + '─' * 20 + '\n' + text + '\n'


def parse_lines(data):
    """(entries, rest): the complete JSON lines in data, and the incomplete last line."""
    *lines, rest = data.split(b'\n')
    entries = []
    for line in lines:
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            continue
    return entries, rest


def history(path, conv, count=HISTORY_MESSAGES, max_bytes=HISTORY_BYTES):
    """(messages, offset): the last count messages in the transcript's last max_bytes, and the
    offset reading stopped at (the end of the last complete line)."""
    with open(path, 'rb') as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        start = max(0, size - max_bytes)
        f.seek(start)
        data = f.read(size - start)
    if start > 0:  # drop the partial first line
        cut = data.find(b'\n')
        data = data[cut + 1:] if cut >= 0 else b''
        start = size - len(data)
    entries, rest = parse_lines(data)
    messages = [m for m in (conv.feed(e) for e in entries) if m]
    return messages[-count:] if count else [], size - len(rest)


def follow(args, out=sys.stdout):
    """Print the conversation, then keep reading the transcript as it grows."""
    fixed = Path(args.transcript).expanduser() if args.transcript else (
        project_dir(args.repo) / f'{args.session}.jsonl' if args.session else None)
    folder = project_dir(args.repo)
    path, offset, rest, conv, looked = None, 0, b'', Conversation(), 0.0
    waiting_shown = False
    while True:
        now = time.monotonic()
        if path is None or (fixed is None and now - looked >= FIND_SECONDS):
            looked = now
            found = fixed if fixed is not None else newest_transcript(folder)
            if found is not None and found.exists() and found != path:
                path, conv, rest = found, Conversation(), b''
                try:
                    messages, offset = history(path, conv, args.history)
                except OSError:
                    path = None
                    messages = []
                if path is not None:
                    out.write(f'== session {path.stem} ==\n')
                    for message in messages:
                        out.write(format_message(message))
                    out.flush()
            elif path is None and not waiting_shown:
                out.write(f'{NO_DATA}: waiting for {fixed or folder}\n')
                out.flush()
                waiting_shown = True
        if path is not None:
            try:
                size = path.stat().st_size
                if size < offset:  # rewritten from the start
                    offset, rest, conv = 0, b'', Conversation()
                if size > offset:
                    with open(path, 'rb') as f:
                        f.seek(offset)
                        data = f.read(size - offset)
                    offset = size
                    entries, rest = parse_lines(rest + data)
                    for entry in entries:
                        message = conv.feed(entry)
                        if message:
                            out.write(format_message(message))
                    out.flush()
            except OSError:
                pass
        if not args.follow:
            return 0
        time.sleep(POLL_SECONDS)


# decisions ------------------------------------------------------------------------------------

def decisions_section(text):
    """The lines of open-items.md's Decisions section, or None without one."""
    found, inside = [], False
    for line in text.splitlines():
        if DECISIONS_SECTION.match(line):
            inside = True
        elif inside and NEXT_H2.match(line):
            break
        elif inside:
            found.append(line)
    return found if inside else None


def decision_items(lines, limit=MAX_DECISIONS, chars=200):
    """The section's ranked items (lines that start a list item), the first limit of them,
    each cut to chars characters, and the count of items in all."""
    items = [shorten(line, chars) for line in lines if ITEM.match(line)]
    return items[:limit], len(items)


def waiting_lines(data, now):
    """The waiting runs saved by the open-items hook, one line each."""
    if not isinstance(data, dict) or not isinstance(data.get('runs'), list):
        return [f'Waiting approvals: {NO_DATA}']
    checked = stamp_seconds(data.get('checked'))
    when = f' (checked {age_text(now - checked)} ago)' if checked is not None else ''
    runs = [r for r in data['runs'] if isinstance(r, dict)]
    if not runs:
        return [f'Waiting approvals: none{when}']
    lines = [f'Waiting approvals: {len(runs)}{when}']
    for run in runs:
        created = stamp_seconds(run.get('created'))
        waited = f'waiting {age_text(now - created)}' if created is not None else 'waiting since an unknown time'
        lines.append(f'- {run.get("repo", "?")} {run.get("workflow", "")} {run.get("url") or run.get("id", "")}'
                     f' ({waited})')
    for warning in data.get('warnings') or []:
        lines.append(f'  warning: {warning}')
    return lines


def pace_line(now):
    """The status line's usage and pace line, or a note when it cannot be built."""
    if usage is None:
        return 'Pace: claude_usage.py not found'
    try:
        return 'Pace: ' + usage.status_line(usage.load(), usage.threshold_override(), now,
                                            presence=usage.current_presence(now))
    except Exception as error:  # noqa: BLE001 - the pane shows the error instead of stopping
        return f'Pace: not available ({error})'


def screen_rows(lines, cols):
    """How many rows of a cols-wide pane the lines fill once wrapped (watch wraps long lines)."""
    return sum(max(1, -(-len(line) // cols)) for line in lines)


def fit_items(lines, rows, cols):
    """(items, total): as many of the section's ranked items as fill at most rows rows, up to
    MAX_DECISIONS: each cut to two lines of the pane when all of them fit that way, otherwise
    each cut to one line."""
    _, total = decision_items(lines, limit=None)
    wanted = min(total, MAX_DECISIONS)
    two, _ = decision_items(lines, limit=wanted, chars=max(40, 2 * cols - 2))
    if screen_rows(two, cols) <= rows:
        return two, total
    one, _ = decision_items(lines, limit=min(wanted, max(0, rows)), chars=max(10, cols - 1))
    return one, total


def decisions_text(now, cols, rows=None):
    """Pane 3's text: the pace and waiting approvals first, so they always show, then as many
    ranked Decisions items as fit the pane's rows less one spare row (the whole list when rows
    is None)."""
    out = [pace_line(now)]
    out += waiting_lines(read_json(STATE_DIR / 'waiting-runs.json'), now)
    out.append('')
    try:
        text = (STATE_DIR / 'open-items.md').read_text(encoding='utf-8')
    except (OSError, ValueError):
        text = None
    lines = decisions_section(text) if text is not None else None
    if lines is None:
        out.append(f'Decisions: {NO_DATA}')
        return '\n'.join(out)
    # One row for the heading and one spare, since watch may keep the pane's last row empty.
    room = None if rows is None else rows - screen_rows(out, cols) - 2
    if room is None:
        items, total = decision_items(lines, chars=max(40, 2 * cols - 2))
    else:
        items, total = fit_items(lines, room, cols)
    if total > len(items):
        out.append(f'Decisions: first {len(items)} of {total} shown')
    else:
        out.append(f'Decisions: {total} items')
    out += items or ([] if total else ['None'])
    return '\n'.join(out)


# agents ---------------------------------------------------------------------------------------

# The attention states of background-tasks.json version 2, most urgent first, with the label
# pane 4 shows and the terminal style that makes the line stand out under `watch -c`.
ATTENTION = {
    'needs_you': ('NEEDS YOU', '\033[1;7m'),  # bold, reverse video
    'error': ('ERROR', '\033[1m'),  # bold
}
ATTENTION_ORDER = {'needs_you': 0, 'error': 1}
PLAIN = '\033[0m'


def attention_of(task, version):
    """'needs_you', 'error' or None: a task's attention in a version 2 file; None in version 1."""
    if version < 2:
        return None
    value = task.get('attention')
    return value if value in ATTENTION else None


def tasks_data(data):
    """(version, [(session id, saved_at, tasks, recent)]), sessions newest first, from
    background-tasks.json as tools/claude_tasks_hook.py writes it, or None when the file is not in
    that form. Version 1 has no attention and no "recent" list, so both are left out of it."""
    if not isinstance(data, dict) or not isinstance(data.get('sessions'), dict):
        return None
    version = data.get('version')
    version = version if isinstance(version, int) and not isinstance(version, bool) and version > 0 else 1
    sessions = []
    for session, entry in data['sessions'].items():
        if not isinstance(entry, dict):
            continue
        saved = stamp_seconds(entry.get('saved_at'))
        tasks = entry.get('tasks')
        tasks = [t for t in tasks if isinstance(t, dict)] if isinstance(tasks, list) else []
        recent = entry.get('recent') if version >= 2 else None
        recent = [t for t in recent if isinstance(t, dict)] if isinstance(recent, list) else []
        sessions.append((str(session), saved, tasks, recent))
    sessions.sort(key=lambda s: s[1] or 0, reverse=True)
    return version, sessions


def session_rows(tasks, recent, version, now):
    """[(rank, attention, task, ended)]: the tasks in flight and those that ended in the last
    RECENT_SECONDS, needs_you first, then error, then the rest, each group in the file's order."""
    rows = []
    for task in tasks:
        state = attention_of(task, version)
        rows.append((ATTENTION_ORDER.get(state, 2), state, task, False))
    for task in recent:
        ended = stamp_seconds(task.get('ended_at'))
        if ended is not None and now - ended > RECENT_SECONDS:
            continue
        state = attention_of(task, version)
        rows.append((ATTENTION_ORDER.get(state, 3), state, task, True))
    rows.sort(key=lambda row: row[0])
    return rows


def task_lines(task, cols, state=None, ended=False, now=None, ansi=False):
    """A task's line (type, agent type, status, description) and, for needs_you or error, the
    reason on a second line; both marked with the label, and in bold or reverse video with ansi."""
    kind = str(task.get('type') or '?')
    if task.get('agent_type'):
        kind += f' {task["agent_type"]}'
    if state is not None:
        label = ATTENTION[state][0]
    elif ended:
        label = 'finished'
    else:
        label = str(task.get('status') or '')
    what = task.get('description') or task.get('name') or task.get('id') or ''
    mark = '>' if state is not None else '-'
    head = f'{mark} {kind} [{label}] ' if label else f'{mark} {kind} '
    line = head + shorten(what, max(10, cols - len(head)))
    # A long agent name (rl-agent-reviewer) can leave the description under 10 characters: the
    # whole line is then cut to the pane
    lines = [line if len(line) <= cols else shorten(line, cols)]
    if state is not None:
        reason = task.get('attention_reason')
        ended_at = stamp_seconds(task.get('ended_at')) if ended else None
        if ended_at is not None and now is not None:
            reason = f'{reason}; ' if reason else ''
            reason += f'ended {age_text(now - ended_at)} ago'
        if reason:
            lines.append('    ' + shorten(reason, max(10, cols - 4)))
        if ansi:
            style = ATTENTION[state][1]
            lines = [f'{style}{line}{PLAIN}' for line in lines]
    return lines


def task_line(task, cols):
    """One task's first line, unmarked."""
    return task_lines(task, cols)[0]


def agents_text(now, cols, ansi=False):
    """Pane 4's text: one line per task in flight and per task that ended in an error in the last
    hour, those that need the operator first, then the errors, then the running ones."""
    path = STATE_DIR / 'background-tasks.json'
    found = tasks_data(read_json(path))
    if found is None:
        return (f'Background work: {NO_DATA} ({path.name} is written by tools/claude_tasks_hook.py '
                'at the next stop of a session or an agent, once that hook is installed)')
    version, sessions = found
    grouped = [(session, saved, session_rows(tasks, recent, version, now))
               for session, saved, tasks, recent in sessions]
    every = [row for _, _, rows in grouped for row in rows]
    running = [task for _, state, task, ended in every if state is None and not ended]
    needs = sum(1 for _, state, _, _ in every if state == 'needs_you')
    errors = sum(1 for _, state, _, _ in every if state == 'error')
    newest = next((saved for _, saved, _ in grouped if saved is not None), None)
    when = f', listed {age_text(now - newest)} ago' if newest is not None else ''
    by_type = {}
    for task in running:
        name = task.get('agent_type') or task.get('type') or '?'
        by_type[name] = by_type.get(name, 0) + 1
    counts = ', '.join(f'{n} {name}' for name, n in sorted(by_type.items()))
    head = f'Background work: {len(running)} running' + (f' ({counts})' if counts else '')
    if needs:
        head += f', {needs} needs you'
    if errors:
        head += f', {errors} error' + ('s' if errors > 1 else '')
    out = [head + when]

    def rows_text(rows):
        return [line for _, state, task, ended in rows
                for line in task_lines(task, cols, state, ended, now, ansi)]

    if len(grouped) == 1:
        out += rows_text(grouped[0][2])
        return '\n'.join(out)
    # The sessions with an agent that needs the operator come first, then those with an error.
    grouped.sort(key=lambda g: min((row[0] for row in g[2]), default=4))
    for session, saved, rows in grouped:
        age = f', listed {age_text(now - saved)} ago' if saved is not None else ''
        in_flight = sum(1 for _, _, _, ended in rows if not ended)
        out.append(f'Session {session[:8]}: {in_flight} running{age}')
        out += rows_text(rows)
    return '\n'.join(out)


# openitems ------------------------------------------------------------------------------------

def wrap_text(text, cols):
    """The text's lines wrapped to cols columns, a list item's continuation lines indented."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            out.append('')
            continue
        lead = len(line) - len(line.lstrip())
        match = ITEM.match(line)
        indent = ' ' * (match.end() if match else lead)
        if len(indent) > cols // 2:
            indent = ''
        out += textwrap.wrap(line, cols, subsequent_indent=indent, drop_whitespace=True,
                             break_on_hyphens=False) or ['']
    return out


def clamp_top(top, total, height):
    """The first line shown, kept so the view never runs past the end."""
    return max(0, min(top, max(0, total - height)))


def file_key(path):
    """What changes when the file is written: inode, size and modification time."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_ino, st.st_size, st.st_mtime_ns)


def file_text(path):
    try:
        return Path(path).read_text(encoding='utf-8', errors='replace')
    except OSError:
        return f'{NO_DATA}: {path} does not exist yet'


QUIT_KEYS = (ord('q'), ord('Q'))


def is_quit(key):
    """True for a key that quits the viewer."""
    return key in QUIT_KEYS


def scroll(top, key, height, total):
    """The new first line after a key or wheel step; None for a key that does not scroll."""
    page = max(1, height - 1)
    steps = {
        curses.KEY_UP: -1, ord('k'): -1, curses.KEY_DOWN: 1, ord('j'): 1,
        curses.KEY_PPAGE: -page, ord('b'): -page, curses.KEY_NPAGE: page, ord(' '): page,
        'wheel-up': -3, 'wheel-down': 3,
    }
    if key in (curses.KEY_HOME, ord('g')):
        return 0
    if key in (curses.KEY_END, ord('G')):
        return clamp_top(total, total, height)
    if key in steps:
        return clamp_top(top + steps[key], total, height)
    return None


def viewer(stdscr, path, interval):
    """The curses loop of pane 5."""
    curses.curs_set(0)
    curses.use_default_colors()
    wheel_up = getattr(curses, 'BUTTON4_PRESSED', 0)
    wheel_down = getattr(curses, 'BUTTON5_PRESSED', 0)
    curses.mousemask(wheel_up | wheel_down)
    stdscr.timeout(int(interval * 1000))
    key_seen, top, lines, size, loaded = object(), 0, [], None, 0.0
    while True:
        rows, cols = stdscr.getmaxyx()
        height = max(1, rows - 1)
        current = file_key(path)
        if current != key_seen or (rows, cols) != size:
            if current != key_seen:
                loaded = time.time()
            key_seen, size = current, (rows, cols)
            lines = wrap_text(file_text(path), max(10, cols - 1))
        top = clamp_top(top, len(lines), height)
        stdscr.erase()
        for i, line in enumerate(lines[top:top + height]):
            stdscr.addnstr(i, 0, line, cols - 1)
        end = min(len(lines), top + height)
        # The key hints come first, since the line is cut to the pane's width (about 50
        # columns unzoomed in a 160-column window).
        status = (f' q quits · prefix+z zooms · lines {top + 1 if lines else 0}-{end} of {len(lines)} · '
                  f'arrows, PgUp/PgDn, g/G, wheel · {Path(path).name} · '
                  f'reloaded {datetime.fromtimestamp(loaded, NEW_YORK):%H:%M:%S}')
        stdscr.addnstr(rows - 1, 0, status.ljust(cols - 1), cols - 1, curses.A_REVERSE)
        stdscr.refresh()
        ch = stdscr.getch()
        if is_quit(ch):
            return 0
        if ch == curses.KEY_MOUSE:
            try:
                _, _, _, _, state = curses.getmouse()
            except curses.error:
                continue
            ch = 'wheel-up' if state & wheel_up else 'wheel-down' if wheel_down and state & wheel_down else None
        new = scroll(top, ch, height, len(lines))
        if new is not None:
            top = new


def open_items(args):
    path = STATE_DIR / 'open-items.md'
    if args.once or not sys.stdout.isatty():
        print(file_text(path))
        return 0
    try:
        return curses.wrapper(viewer, path, args.interval) or 0
    except KeyboardInterrupt:  # Ctrl+C quits like q
        return 0


# notify ---------------------------------------------------------------------------------------

# I1-238: a desktop notification for what needs the operator, sent only when pane 1 is not on
# screen, after kmux's alerts, which skip "the alert when the work is already on your screen".
CONSOLE_SESSION = 'rl-console'
# The console's own tmux server (tmux -L), as rl-console.sh builds it
CONSOLE_SOCKET = 'rl-console'
CONSOLE_WINDOW = 'work'
CLAUDE_PANE_TITLE = '1 claude'
NOTIFIED_FILE = 'console-notified.json'
NOTIFIED_VERSION = 1
COMMAND_SECONDS = 3
SSH_HOST = 'git@github.com'
APP_NAME = 'rl-console'


def run_quiet(command, env=None):
    """(exit code, standard output) of a command with a timeout, or (None, '') when it cannot run."""
    import subprocess  # here, so the panes that start no process never load it
    try:
        res = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                             timeout=COMMAND_SECONDS, env=env, check=False)
    except (OSError, subprocess.SubprocessError):
        return None, ''
    return res.returncode, res.stdout


def claude_pane_on_screen():
    """True when pane 1 of rl-console is the active pane of the work window, that window is the
    session's current window, and a client is attached; False otherwise (no tmux, no session,
    no client). Asked of the console's own tmux server (tmux -L rl-console)."""
    code, out = run_quiet(['tmux', '-L', CONSOLE_SOCKET, 'list-panes', '-t',
                           f'={CONSOLE_SESSION}:{CONSOLE_WINDOW}', '-F',
                           '#{session_attached} #{window_active} #{pane_active} #{@rl_title}'])
    if code != 0:
        return False
    for line in out.splitlines():
        parts = line.split(' ', 3)
        if len(parts) == 4 and parts[3] == CLAUDE_PANE_TITLE:
            attached, window_active, pane_active = parts[:3]
            return attached not in ('', '0') and window_active == '1' and pane_active == '1'
    return False


def ssh_state():
    """'open' when the SSH connection-sharing master for GitHub runs (ssh -O check, which opens
    no connection and needs no touch of the security key), 'closed' when it does not, None when
    ssh cannot be run."""
    code, _ = run_quiet(['ssh', '-O', 'check', '-o', 'BatchMode=yes', SSH_HOST])
    if code is None:
        return None
    return 'open' if code == 0 else 'closed'


def usage_stops(now):
    """['<window>:<reset>'] for each window whose reading calls for the usage stop now."""
    if usage is None:
        return []
    try:
        due = usage.should_stop(usage.load(), usage.load_history(), now, usage.threshold_override(),
                                usage.current_presence(now))
    except Exception:  # noqa: BLE001 - no notification rather than a stopped pane
        return []
    return sorted(f'{name}:{reset}' for name, reset, _, _ in due)


def first_decision():
    """The first ranked item of open-items.md's Decisions section, or None."""
    try:
        text = (STATE_DIR / 'open-items.md').read_text(encoding='utf-8')
    except (OSError, ValueError):
        return None
    lines = decisions_section(text)
    items, _ = decision_items(lines or [], limit=1, chars=500)
    if not items or re.match(r'^\s*(\d+[a-z0-9]*[.)]|[-*+])\s+None\.?\s*$', items[0]):
        return None
    return items[0]


DECISION_KEY_CHARS = 80
# An estimate or a waited time: a number (with "~", a decimal or a range such as "1-2") followed
# by min, minutes, m, h, hr, hrs, hour or hours, "agent" allowed between them ("1.5 agent hours")
DURATION = re.compile(r'~?\d+(?:[.,]\d+)?(?:\s*[-\u2013]\s*\d+(?:[.,]\d+)?)?\s*'
                      r'(?:agent\s+)?(?:minutes?|mins?|m|hours?|hrs?|h)\b', re.IGNORECASE)


def decision_key(item):
    """A key for a ranked item that stays the same while only its estimate or waited time changes:
    the item's marker (its ID, such as "0a1n.", or its rank) and the first DECISION_KEY_CHARS
    characters of its text, after every duration (a number followed by min, minutes, m, h, hr,
    hour or hours, as in "Estimate 5 min" or "waited 2 h") is removed, along with bold marks and
    extra spaces. The text is kept as well as the marker because open-items.md reuses markers
    (two items "0a1b.") and many headlines start with the same word ("SECURITY", "ANSWERED"), so
    a new first item under an old marker is still new. None for None."""
    if item is None:
        return None
    found = ITEM.match(item)
    marker = found.group(1) if found else ''
    rest = item[found.end():] if found else item
    text = ' '.join(DURATION.sub('', rest.replace('**', '')).split())
    return f'{marker} {text[:DECISION_KEY_CHARS].rstrip()}'.strip()


def needs_you_tasks(now):
    """{'<session>:<task id>': description} for each task that needs the operator (version 2):
    in flight, or in "recent" (an agent that stopped while marked needs_you, for RECENT_SECONDS
    after it ended). The key is the same in both lists, so a task that moves from one to the
    other is not new."""
    found = tasks_data(read_json(STATE_DIR / 'background-tasks.json'))
    if found is None:
        return {}
    version, sessions = found
    return {f'{session}:{task.get("id") or task.get("description")}':
            shorten(task.get('description') or task.get('id') or '', 120)
            + (f' ({shorten(task["attention_reason"], 120)})' if task.get('attention_reason') else '')
            for session, _, tasks, recent in sessions
            for _, state, task, _ in session_rows(tasks, recent, version, now)
            if state == 'needs_you'}


def current_events(now):
    """What the notifications are about, now: usage stops, the SSH state, the first decision and
    the agents that need the operator."""
    first = first_decision()
    return {'usage_stops': usage_stops(now), 'ssh': ssh_state(), 'first_decision': first,
            'first_decision_key2': decision_key(first), 'needs_you': needs_you_tasks(now)}


def new_events(before, now_state):
    """[(urgency, summary, body)] for what is new since the saved state. With no saved value for
    a kind (the first run), nothing of that kind is new: the state is only recorded."""
    events = []
    if 'usage_stops' in before:
        for key in now_state['usage_stops']:
            if key not in before['usage_stops']:
                window = key.split(':', 1)[0]
                events.append(('critical', 'RussetLeaf: usage stop',
                               f'The {window} window calls for the usage stop: the agents stop and '
                               'restart after its reset.'))
    # Normal urgency: the shared connection also ends 10 minutes after every burst of pushes
    # (ControlPersist 10m), so a closing is news only when a push is waiting, which the console
    # cannot see; GNOME lets a normal notification go after a few seconds.
    if before.get('ssh') == 'open' and now_state['ssh'] == 'closed':
        events.append(('normal', 'RussetLeaf: SSH connection closed',
                       'A push waiting on SSH needs the connection opened again with ssh -T git@github.com.'))
    # The first item is new only when its key changes, so an edit to its estimate or waited time
    # is not; a file saved before this form of the key ("first_decision_key2"; the earlier
    # "first_decision_key" was the headline alone) is keyed from its saved text
    if 'first_decision' in before and now_state['first_decision']:
        old_key = before.get('first_decision_key2', decision_key(before['first_decision']))
        if now_state['first_decision_key2'] != old_key:
            events.append(('normal', 'RussetLeaf: new first decision', now_state['first_decision']))
    if 'needs_you' in before:
        for key, what in now_state['needs_you'].items():
            if key not in before['needs_you']:
                events.append(('normal', 'RussetLeaf: an agent needs you', what))
    return events


def notify_env():
    """The environment for notify-send: tmux gives its panes the environment of the shell that
    started the tmux server, so when that held no DBUS_SESSION_BUS_ADDRESS, the user's session bus
    at $XDG_RUNTIME_DIR/bus (/run/user/<uid>/bus) is named."""
    env = dict(os.environ)
    if not env.get('DBUS_SESSION_BUS_ADDRESS'):
        runtime = env.get('XDG_RUNTIME_DIR') or f'/run/user/{os.getuid()}'
        bus = Path(runtime) / 'bus'
        if bus.exists():
            env['DBUS_SESSION_BUS_ADDRESS'] = f'unix:path={bus}'
    return env


def send_notification(urgency, summary, body):
    """Send one desktop notification with notify-send; True when it was sent."""
    code, _ = run_quiet(['notify-send', f'--app-name={APP_NAME}', f'--urgency={urgency}', summary, body],
                        env=notify_env())
    return code == 0


def save_notified(state):
    """Write the notified state through a temporary file in the same folder."""
    path = STATE_DIR / NOTIFIED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    temp.write_text(json.dumps(dict(state, version=NOTIFIED_VERSION), indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def notify_check(now):
    """Send a notification for each new event when pane 1 is not on screen, and save the state,
    so each event notifies once; an event that happens while pane 1 is on screen is recorded and
    not sent. An SSH state that cannot be read keeps the saved one. Returns a note for the pane
    when a notification could not be sent, else None."""
    saved = read_json(STATE_DIR / NOTIFIED_FILE)
    before = saved if isinstance(saved, dict) and saved.get('version') == NOTIFIED_VERSION else {}
    state = current_events(now)
    if state['ssh'] is None and 'ssh' in before:
        state['ssh'] = before['ssh']
    events = new_events(before, state)
    failed = 0
    if events and not claude_pane_on_screen():
        for urgency, summary, body in events:
            if not send_notification(urgency, summary, body):
                failed += 1
    save_notified(state)
    if failed:
        return f'Notifications: {failed} could not be sent (notify-send failed or is not installed)'
    return None


def notify_test():
    """Send one test notification at once, whatever pane is active; exit code 0 when sent."""
    if send_notification('normal', 'RussetLeaf: console notifications work',
                         'This test notification came from the console (claude_console.py notify --test).'):
        print('Test notification sent.')
        return 0
    print('The test notification could not be sent: notify-send failed or is not installed.')
    return 1


# main -----------------------------------------------------------------------------------------

def parse_args(argv):
    parser = argparse.ArgumentParser(prog='claude_console.py', description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='command', required=True)
    conv = sub.add_parser('conversation', help='pane 2: the operator\'s messages and the replies')
    conv.add_argument('--follow', action='store_true', help='keep reading the transcript')
    conv.add_argument('--session', help='session id (the transcript <id>.jsonl in the repo\'s folder)')
    conv.add_argument('--transcript', help='transcript file, in place of --session')
    conv.add_argument('--repo', default=str(DEFAULT_REPO), help='repo whose transcripts are read')
    conv.add_argument('--history', type=int, default=HISTORY_MESSAGES,
                      help='messages shown from before the start (default 10)')
    sub.add_parser('decisions', help='pane 3: decisions, waiting approvals and pace')
    agents = sub.add_parser('agents', help='pane 4: background work')
    agents.add_argument('--ansi', action='store_true',
                        help='mark needs-you and error lines in bold and reverse video (for watch -c)')
    agents.add_argument('--notify', action='store_true',
                        help='after drawing, send a desktop notification for each new event (I1-238)')
    notify = sub.add_parser('notify', help='check for new events and notify once; --test sends a test')
    notify.add_argument('--test', action='store_true', help='send one test notification and exit')
    items = sub.add_parser('openitems', help='pane 5: open-items.md, scrollable, reloading')
    items.add_argument('--once', action='store_true', help='print the file once and exit')
    items.add_argument('--interval', type=float, default=1.0, help='seconds between checks (default 1)')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    now = time.time()
    try:
        if args.command == 'conversation':
            return follow(args)
        if args.command == 'decisions':
            print(decisions_text(now, width(), height()))
        elif args.command == 'agents':
            print(agents_text(now, width(), ansi=args.ansi))
            if args.notify:
                note = notify_check(now)
                if note:
                    print(note)
        elif args.command == 'notify':
            if args.test:
                return notify_test()
            note = notify_check(now)
            if note:
                print(note)
                return 1
        elif args.command == 'openitems':
            return open_items(args)
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
