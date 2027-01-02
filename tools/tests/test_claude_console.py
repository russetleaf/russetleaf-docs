# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_console.py: the panes of the operator's tmux console."""
import curses
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOL = Path(__file__).resolve().parents[1] / 'claude_console.py'
SPEC = importlib.util.spec_from_file_location('claude_console', TOOL)
TASKS_HOOK = Path(__file__).resolve().parents[1] / 'claude_tasks_hook.py'
NOW = 1798500000.0  # 2026-12-28 18:20 New York


def load_module(state_home, home):
    os.environ['XDG_STATE_HOME'] = state_home
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    module.STATE_DIR = Path(state_home) / 'russetleaf'
    module.PROJECTS_DIR = Path(home) / '.claude' / 'projects'
    return module


def operator(text, stamp='2026-12-28T23:20:00Z'):
    return {'type': 'user', 'timestamp': stamp, 'origin': {'kind': 'human'},
            'message': {'role': 'user', 'content': text}}


def notice(stamp='2026-12-28T23:21:00Z'):
    return {'type': 'user', 'timestamp': stamp, 'origin': {'kind': 'task-notification'},
            'message': {'role': 'user', 'content': '<task-notification><task-id>a1</task-id></task-notification>'}}


def assistant(text, stop='end_turn', stamp='2026-12-28T23:20:30Z'):
    return {'type': 'assistant', 'timestamp': stamp,
            'message': {'role': 'assistant', 'stop_reason': stop, 'content': [{'type': 'text', 'text': text}]}}


def tool_result():
    return {'type': 'user', 'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'ok'}]}}


def meta(text):
    return {'type': 'user', 'isMeta': True, 'message': {'role': 'user', 'content': text}}


class ConsoleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved_env = dict(os.environ)
        self.state = Path(self.tmp.name) / 'state'
        self.home = Path(self.tmp.name) / 'home'
        (self.state / 'russetleaf').mkdir(parents=True)
        self.mod = load_module(str(self.state), str(self.home))

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.saved_env)
        self.tmp.cleanup()

    def write_state(self, name, data):
        path = self.state / 'russetleaf' / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        return path


class ConversationTest(ConsoleTest):
    def test_operator_messages_and_final_replies_only(self):
        conv = self.mod.Conversation()
        entries = [operator('What is next?'), assistant('Let me look.', stop='tool_use'), tool_result(),
                   assistant('The next brief is R46.'), meta('Stop hook feedback: add the Pace line'),
                   assistant('Pace: on the line.'), notice(), assistant('Nothing needs you.'),
                   operator('B, please')]
        got = [m for m in (conv.feed(e) for e in entries) if m]
        self.assertEqual([(who, text) for who, _, text in got],
                         [('operator', 'What is next?'), ('reply', 'The next brief is R46.'),
                          ('reply', 'Pace: on the line.'), ('operator', 'B, please')])

    def test_a_notice_in_the_middle_of_the_operators_turn_keeps_its_reply(self):
        conv = self.mod.Conversation()
        entries = [operator('Run the checks'), assistant('Running.', stop='tool_use'), tool_result(),
                   notice(), assistant('The checks pass.'),
                   notice(), operator('And the build?'), assistant('It passes too.', stop='stop_sequence'),
                   notice(), assistant('An agent finished.')]
        got = [m for m in (conv.feed(e) for e in entries) if m]
        self.assertEqual([(who, text) for who, _, text in got],
                         [('operator', 'Run the checks'), ('reply', 'The checks pass.'),
                          ('operator', 'And the build?'), ('reply', 'It passes too.')])

    def test_reply_ends_come_from_the_hook(self):
        self.assertIsNotNone(self.mod.hook)
        self.assertEqual(self.mod.REPLY_ENDS, self.mod.hook.REPLY_ENDS)

    def test_replies_before_the_first_input_are_skipped(self):
        conv = self.mod.Conversation()
        self.assertIsNone(conv.feed(assistant('from a turn whose start was not read')))

    def test_system_reminders_are_removed_from_messages(self):
        conv = self.mod.Conversation()
        got = conv.feed(operator('<system-reminder>context</system-reminder>Go on'))
        self.assertEqual(got[2], 'Go on')

    def test_format_message_uses_new_york_time(self):
        text = self.mod.format_message(('operator', NOW, 'hello'))
        self.assertTrue(text.startswith('── 18:20 operator'), text)
        self.assertIn('\nhello\n', text)

    def test_project_dir_replaces_every_other_character(self):
        self.assertEqual(self.mod.project_dir('/home/a.b/GitHub/russetleaf-docs').name,
                         '-home-a-b-GitHub-russetleaf-docs')

    def transcript(self, repo, session, entries):
        folder = self.mod.project_dir(repo)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f'{session}.jsonl'
        path.write_text(''.join(json.dumps(e) + '\n' for e in entries), encoding='utf-8')
        return path

    def args(self, repo, **kw):
        return type('Args', (), dict(dict(follow=False, session=None, transcript=None, repo=repo,
                                          history=10), **kw))()

    def test_history_of_a_named_session(self):
        repo = str(Path(self.tmp.name) / 'repo')
        self.transcript(repo, 'aaa', [operator('first'), assistant('reply one')])
        self.transcript(repo, 'bbb', [operator('other session')])
        out = io.StringIO()
        self.assertEqual(self.mod.follow(self.args(repo, session='aaa'), out), 0)
        self.assertIn('== session aaa ==', out.getvalue())
        self.assertIn('first', out.getvalue())
        self.assertIn('reply one', out.getvalue())
        self.assertNotIn('other session', out.getvalue())

    def test_newest_transcript_without_a_session(self):
        repo = str(Path(self.tmp.name) / 'repo')
        old = self.transcript(repo, 'old', [operator('old one')])
        os.utime(old, (NOW - 100, NOW - 100))
        self.transcript(repo, 'new', [operator('new one')])
        out = io.StringIO()
        self.mod.follow(self.args(repo), out)
        self.assertIn('new one', out.getvalue())
        self.assertNotIn('old one', out.getvalue())

    def test_missing_session_says_no_data(self):
        out = io.StringIO()
        self.mod.follow(self.args(str(Path(self.tmp.name) / 'repo'), session='nope'), out)
        self.assertIn('no data yet', out.getvalue())

    def test_history_keeps_the_last_messages_and_skips_a_partial_line(self):
        repo = str(Path(self.tmp.name) / 'repo')
        path = self.transcript(repo, 's', [operator(f'message {i}') for i in range(5)])
        with open(path, 'a', encoding='utf-8') as f:
            f.write('{"type": "user", "incompl')
        conv = self.mod.Conversation()
        messages, offset = self.mod.history(path, conv, count=2)
        self.assertEqual([m[2] for m in messages], ['message 3', 'message 4'])
        self.assertEqual(offset, path.stat().st_size - len('{"type": "user", "incompl'))

    def test_history_from_the_middle_of_a_large_file(self):
        repo = str(Path(self.tmp.name) / 'repo')
        path = self.transcript(repo, 's', [operator('x' * 200)] * 50 + [operator('last')])
        messages, _ = self.mod.history(path, self.mod.Conversation(), count=1, max_bytes=1000)
        self.assertEqual(messages[0][2], 'last')


class DecisionsTest(ConsoleTest):
    OPEN_ITEMS = ('# Open items\n\nDone: things.\n\n## Decisions\n\n**Ranked list.**\n\n'
                  + ''.join(f'{i}. Item {i} ' + 'word ' * 60 + '\n' for i in range(1, 20))
                  + '\n## Open items\n\n1. Not a decision\n')

    def test_section_items_are_cut_to_fifteen_and_two_lines(self):
        self.write_state('open-items.md', self.OPEN_ITEMS)
        text = self.decisions(50, rows=60)
        self.assertIn('Decisions: first 15 of 19 shown', text)
        self.assertIn('15. Item 15', text)
        self.assertNotIn('16. Item 16', text)
        self.assertNotIn('Not a decision', text)
        line = next(x for x in text.splitlines() if x.startswith('1. Item 1 '))
        self.assertLessEqual(len(line), 98)
        self.assertGreater(len(line), 50)
        self.assertTrue(line.endswith('…'))

    def test_pace_and_approvals_come_first_and_items_fit_a_short_pane(self):
        self.write_state('open-items.md', self.OPEN_ITEMS)
        self.write_state('waiting-runs.json', {'checked': NOW, 'runs': [
            {'repo': 'russetleaf-infra', 'id': 7, 'workflow': 'opentofu-apply', 'created': NOW - 60}]})
        text = self.decisions(50, rows=20)
        lines = text.splitlines()
        self.assertEqual(lines[0], 'Pace: test')
        self.assertTrue(lines[1].startswith('Waiting approvals: 1'))
        self.assertLessEqual(self.mod.screen_rows(lines, 50), 19)  # one row spare for watch
        heading = next(x for x in lines if x.startswith('Decisions:'))
        shown = [x for x in lines if x[:1].isdigit()]
        self.assertEqual(heading, f'Decisions: first {len(shown)} of 19 shown')
        self.assertGreater(len(shown), 10)
        self.assertTrue(all(len(x) <= 49 for x in shown))
        self.assertEqual(shown[0][:9], '1. Item 1')

    def test_a_pane_with_no_room_keeps_the_heading(self):
        self.write_state('open-items.md', self.OPEN_ITEMS)
        text = self.decisions(50, rows=3)
        self.assertIn('Decisions: first 0 of 19 shown', text)
        self.assertTrue(text.startswith('Pace: test'))

    def test_two_lines_each_when_all_fit(self):
        self.write_state('open-items.md', '## Decisions\n\n1. One ' + 'word ' * 30 + '\n2. Two\n')
        text = self.decisions(50, rows=20)
        self.assertIn('Decisions: 2 items', text)
        line = next(x for x in text.splitlines() if x.startswith('1. One'))
        self.assertGreater(len(line), 50)

    def test_height_comes_from_lines(self):
        with mock.patch.dict(os.environ, {'LINES': '22', 'COLUMNS': '53'}):
            self.assertEqual((self.mod.width(), self.mod.height()), (53, 22))

    def decisions(self, cols, rows=None):
        with mock.patch.object(self.mod, 'pace_line', return_value='Pace: test'):
            return self.mod.decisions_text(NOW, cols, rows)

    def test_missing_files_say_no_data(self):
        text = self.decisions(80)
        self.assertIn('Decisions: no data yet', text)
        self.assertIn('Waiting approvals: no data yet', text)
        self.assertIn('Pace:', text)

    def test_waiting_runs_with_their_wait(self):
        self.write_state('waiting-runs.json', {'checked': NOW - 120, 'warnings': ['docs: no answer'], 'runs': [
            {'repo': 'russetleaf-infra', 'id': 7, 'url': 'https://example.invalid/runs/7',
             'workflow': 'opentofu-apply', 'created': NOW - 3 * 3600}]})
        lines = self.mod.waiting_lines(json.loads((self.state / 'russetleaf' / 'waiting-runs.json').read_text()), NOW)
        self.assertEqual(lines[0], 'Waiting approvals: 1 (checked 2 min ago)')
        self.assertIn('russetleaf-infra opentofu-apply https://example.invalid/runs/7 (waiting 3 h)', lines[1])
        self.assertIn('warning: docs: no answer', lines[2])

    def test_no_waiting_runs(self):
        self.assertEqual(self.mod.waiting_lines({'runs': [], 'checked': NOW}, NOW), ['Waiting approvals: none (checked 0 s ago)'])

    def test_pace_line_from_the_usage_record(self):
        record = {'saved_at': NOW - 30, 'five_hour_used_percentage': 12.0, 'five_hour_resets_at': NOW + 3600,
                  'seven_day_used_percentage': 40.0, 'seven_day_resets_at': NOW + 3 * 86400}
        usage = self.mod.usage
        self.assertIsNotNone(usage)
        with mock.patch.object(usage, 'load', return_value=record), \
                mock.patch.object(usage, 'threshold_override', return_value=None), \
                mock.patch.object(usage, 'load_history', return_value=[]), \
                mock.patch.object(usage, 'current_presence', return_value={'mode': 'present'}):
            line = self.mod.pace_line(NOW)
        self.assertTrue(line.startswith('Pace: 5h 12%'), line)
        self.assertIn('Pace 7d U40%', line)

    def test_pace_line_reports_an_error_instead_of_stopping(self):
        with mock.patch.object(self.mod.usage, 'load', side_effect=RuntimeError('broken')):
            self.assertEqual(self.mod.pace_line(NOW), 'Pace: not available (broken)')


class AgentsTest(ConsoleTest):
    def test_no_file_says_no_data(self):
        self.assertIn('no data yet', self.mod.agents_text(NOW, 80))

    TASKS = [{'id': 'a1', 'type': 'subagent', 'agent_type': 'rl-agent-prep', 'status': 'running',
              'description': 'Build the console'},
             {'id': 'b2', 'type': 'shell', 'status': 'running', 'description': 'CI watch',
              'command': 'gh run watch'},
             {'id': 'c3', 'type': 'subagent', 'agent_type': 'rl-agent-reviewer', 'status': 'completed',
              'description': 'Review done'}]

    def save_stop(self, session, tasks, saved_at, event='Stop'):
        """Write background-tasks.json as tools/claude_tasks_hook.py does for one Stop input: by
        calling the hook when it is in tools/, otherwise in its exact shape (version 1, one entry
        per session with saved_at, event and the tasks in flight, each with id, type, status,
        description and agent_type only)."""
        data = {'session_id': session, 'hook_event_name': event, 'background_tasks': tasks}
        if TASKS_HOOK.exists():
            spec = importlib.util.spec_from_file_location('claude_tasks_hook', TASKS_HOOK)
            tasks_hook = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(tasks_hook)
            tasks_hook.update_tasks(data, tasks_hook.running_tasks(data), saved_at)
            return
        path = self.state / 'russetleaf' / 'background-tasks.json'
        saved = json.loads(path.read_text()) if path.exists() else {'version': 1, 'sessions': {}}
        kept = [{k: str(t[k]) for k in ('id', 'type', 'status', 'description', 'agent_type') if t.get(k) is not None}
                for t in tasks if str(t.get('status') or '').lower() not in {'completed', 'failed', 'killed', 'stopped'}]
        saved['sessions'][session] = {'saved_at': saved_at, 'event': event, 'tasks': kept}
        path.write_text(json.dumps(saved, indent=2) + '\n', encoding='utf-8')

    def test_the_hooks_file_with_its_age(self):
        self.save_stop('11111111-aaaa', self.TASKS, NOW - 90)
        text = self.mod.agents_text(NOW, 80)
        self.assertIn('Background work: 2 running (1 rl-agent-prep, 1 shell), listed 1 min ago', text)
        self.assertIn('- subagent rl-agent-prep [running] Build the console', text)
        self.assertIn('- shell [running] CI watch', text)
        self.assertNotIn('Review done', text)
        self.assertNotIn('Session ', text)
        self.assertNotIn('gh run watch', text)

    def test_two_sessions_are_grouped_and_the_newest_gives_the_age(self):
        self.save_stop('11111111-aaaa', self.TASKS[:1], NOW - 600)
        self.save_stop('22222222-bbbb', self.TASKS[1:2], NOW - 30, event='SubagentStop')
        text = self.mod.agents_text(NOW, 80)
        lines = text.splitlines()
        self.assertEqual(lines[0], 'Background work: 2 running (1 rl-agent-prep, 1 shell), listed 30 s ago')
        self.assertEqual(lines[1], 'Session 22222222: 1 running, listed 30 s ago')
        self.assertEqual(lines[2], '- shell [running] CI watch')
        self.assertEqual(lines[3], 'Session 11111111: 1 running, listed 10 min ago')
        self.assertEqual(lines[4], '- subagent rl-agent-prep [running] Build the console')

    def test_nothing_in_flight(self):
        self.save_stop('11111111-aaaa', [], NOW - 5)
        self.assertEqual(self.mod.agents_text(NOW, 80), 'Background work: 0 running, listed 5 s ago')

    def test_another_shape_says_no_data(self):
        self.write_state('background-tasks.json', {'background_tasks': [{'type': 'shell'}]})
        self.assertIn('no data yet', self.mod.agents_text(NOW, 80))
        self.write_state('background-tasks.json', [{'type': 'monitor', 'description': 'tail'}])
        self.assertIn('no data yet', self.mod.agents_text(NOW, 80))

    def test_unreadable_json_says_no_data(self):
        self.write_state('background-tasks.json', '{not json')
        self.assertIn('no data yet', self.mod.agents_text(NOW, 80))

    def test_long_descriptions_fit_the_pane(self):
        line = self.mod.task_line({'type': 'subagent', 'description': 'x ' * 200}, 40)
        self.assertLessEqual(len(line), 40)


class AgentsAttentionTest(ConsoleTest):
    """background-tasks.json version 2: the contract with tools/claude_tasks_hook.py (I1-237)."""

    def save_v2(self, sessions, version=2):
        self.write_state('background-tasks.json', {'version': version, 'sessions': sessions})

    def session(self, tasks, saved_at=NOW - 60, recent=None):
        entry = {'saved_at': saved_at, 'event': 'Stop', 'tasks': tasks}
        if recent is not None:
            entry['recent'] = recent
        return entry

    RUNNING = {'id': 'a1', 'type': 'subagent', 'agent_type': 'rl-agent-prep', 'status': 'running',
               'description': 'Build the console', 'attention': None}
    WAITING = {'id': 'b2', 'type': 'subagent', 'agent_type': 'rl-agent-prep', 'status': 'running',
               'description': 'Push the branch', 'attention': 'needs_you',
               'attention_reason': 'push waits for the SSH connection'}
    FAILED = {'id': 'c3', 'type': 'shell', 'status': 'failed', 'description': 'CI watch',
              'attention': 'error', 'attention_reason': 'exit code 1'}

    def test_needs_you_first_then_error_then_running_with_reasons(self):
        self.save_v2({'11111111-aaaa': self.session([self.RUNNING, self.WAITING], recent=[self.FAILED])})
        lines = self.mod.agents_text(NOW, 80).splitlines()
        self.assertEqual(lines[0], 'Background work: 1 running (1 rl-agent-prep), 1 needs you, 1 error, listed 1 min ago')
        self.assertEqual(lines[1], '> subagent rl-agent-prep [NEEDS YOU] Push the branch')
        self.assertEqual(lines[2], '    push waits for the SSH connection')
        self.assertEqual(lines[3], '> shell [ERROR] CI watch')
        self.assertEqual(lines[4], '    exit code 1')
        self.assertEqual(lines[5], '- subagent rl-agent-prep [running] Build the console')
        self.assertEqual(len(lines), 6)

    def test_ansi_marks_needs_you_in_reverse_video_and_error_in_bold(self):
        self.save_v2({'11111111-aaaa': self.session([self.RUNNING, self.WAITING], recent=[self.FAILED])})
        lines = self.mod.agents_text(NOW, 80, ansi=True).splitlines()
        self.assertEqual(lines[1], '\033[1;7m> subagent rl-agent-prep [NEEDS YOU] Push the branch\033[0m')
        self.assertEqual(lines[2], '\033[1;7m    push waits for the SSH connection\033[0m')
        self.assertEqual(lines[3], '\033[1m> shell [ERROR] CI watch\033[0m')
        self.assertEqual(lines[5], '- subagent rl-agent-prep [running] Build the console')
        self.assertNotIn('\033', self.mod.agents_text(NOW, 80))

    def test_version_1_ignores_attention_and_recent(self):
        self.save_v2({'11111111-aaaa': self.session([self.RUNNING, self.WAITING], recent=[self.FAILED])},
                     version=1)
        lines = self.mod.agents_text(NOW, 80).splitlines()
        self.assertEqual(lines[0], 'Background work: 2 running (2 rl-agent-prep), listed 1 min ago')
        self.assertEqual(lines[1], '- subagent rl-agent-prep [running] Build the console')
        self.assertEqual(lines[2], '- subagent rl-agent-prep [running] Push the branch')
        self.assertEqual(len(lines), 3)

    def test_a_file_without_a_version_reads_as_version_1(self):
        self.write_state('background-tasks.json', {'sessions': {'s': self.session([self.WAITING])}})
        self.assertIn('[running] Push the branch', self.mod.agents_text(NOW, 80))

    def test_an_unknown_attention_value_shows_as_running(self):
        self.save_v2({'s': self.session([dict(self.RUNNING, attention='later')])})
        self.assertIn('- subagent rl-agent-prep [running] Build the console', self.mod.agents_text(NOW, 80))

    def test_recent_errors_older_than_an_hour_are_left_out(self):
        old = dict(self.FAILED, ended_at=NOW - 3700)
        fresh = dict(self.FAILED, id='d4', description='Lint', ended_at=NOW - 600)
        self.save_v2({'s': self.session([], recent=[old, fresh])})
        text = self.mod.agents_text(NOW, 80)
        self.assertNotIn('CI watch', text)
        self.assertIn('> shell [ERROR] Lint', text)
        self.assertIn('    exit code 1; ended 10 min ago', text)

    def test_a_recent_task_with_no_attention_shows_as_finished(self):
        done = {'id': 'e5', 'type': 'subagent', 'agent_type': 'rl-agent-reviewer', 'status': 'completed',
                'description': 'Review', 'attention': None}
        self.save_v2({'s': self.session([], recent=[done])})
        lines = self.mod.agents_text(NOW, 80).splitlines()
        self.assertEqual(lines[0], 'Background work: 0 running, listed 1 min ago')
        self.assertEqual(lines[1], '- subagent rl-agent-reviewer [finished] Review')

    def test_a_recent_needs_you_entry_shows_as_on_a_task(self):
        stopped = dict(self.WAITING, id='f6', status='completed', ended_at=NOW - 120)
        self.save_v2({'s': self.session([self.RUNNING], recent=[self.FAILED, stopped])})
        lines = self.mod.agents_text(NOW, 80).splitlines()
        self.assertEqual(lines[0], 'Background work: 1 running (1 rl-agent-prep), 1 needs you, 1 error, listed 1 min ago')
        self.assertEqual(lines[1], '> subagent rl-agent-prep [NEEDS YOU] Push the branch')
        self.assertEqual(lines[2], '    push waits for the SSH connection; ended 2 min ago')
        self.assertEqual(lines[3], '> shell [ERROR] CI watch')

    def test_the_session_with_an_agent_waiting_comes_first(self):
        self.save_v2({'11111111-aaaa': self.session([self.RUNNING], saved_at=NOW - 30),
                      '22222222-bbbb': self.session([self.WAITING], saved_at=NOW - 600)})
        lines = self.mod.agents_text(NOW, 80).splitlines()
        self.assertEqual(lines[1], 'Session 22222222: 1 running, listed 10 min ago')
        self.assertEqual(lines[2], '> subagent rl-agent-prep [NEEDS YOU] Push the branch')
        self.assertEqual(lines[4], 'Session 11111111: 1 running, listed 30 s ago')

    def test_lines_fit_the_pane_and_no_command_is_shown(self):
        task = dict(self.WAITING, description='x ' * 200, attention_reason='y ' * 200, command='rm -rf /')
        self.save_v2({'s': self.session([task])})
        for line in self.mod.agents_text(NOW, 40).splitlines()[1:]:
            self.assertLessEqual(len(line), 40)
        self.assertNotIn('rm -rf', self.mod.agents_text(NOW, 40))

    def test_command_line_option(self):
        self.save_v2({'s': self.session([self.WAITING])})
        env = {**os.environ, 'XDG_STATE_HOME': str(self.state), 'COLUMNS': '80'}
        res = subprocess.run([sys.executable, str(TOOL), 'agents', '--ansi'], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('\033[1;7m> subagent rl-agent-prep [NEEDS YOU]', res.stdout)


class NotifyTest(ConsoleTest):
    """I1-238: notifications once per event, only when pane 1 is not on screen."""

    def setUp(self):
        super().setUp()
        self.calls = []
        self.on_screen = False
        self.ssh_code = 0
        self.notify_code = 0
        self.stops = []
        self.mod.run_quiet = self.fake_run
        self.mod.usage_stops = lambda now: list(self.stops)

    def fake_run(self, command, env=None):
        self.calls.append((command, env))
        if command[0] == 'tmux':
            pane1 = '1 1 1' if self.on_screen else '1 1 0'
            return 0, f'{pane1} 1 claude\n1 1 {"0" if self.on_screen else "1"} 2 conversation\n'
        if command[0] == 'ssh':
            return self.ssh_code, ''
        if command[0] == 'notify-send':
            return self.notify_code, ''
        return None, ''

    def sent(self):
        return [c for c, _ in self.calls if c[0] == 'notify-send']

    def decisions(self, first):
        self.write_state('open-items.md', f'# Open items\n\n## Decisions\n\n1. {first}\n2. Other\n\n## Next\n')

    def waiting(self, ids):
        tasks = [{'id': i, 'type': 'subagent', 'status': 'running', 'description': f'Task {i}',
                  'attention': 'needs_you', 'attention_reason': 'a refused command'} for i in ids]
        self.write_state('background-tasks.json',
                         {'version': 2, 'sessions': {'s1': {'saved_at': NOW, 'tasks': tasks}}})

    def test_the_first_check_records_and_sends_nothing(self):
        self.decisions('Brief 300')
        self.waiting(['a1'])
        self.assertIsNone(self.mod.notify_check(NOW))
        self.assertEqual(self.sent(), [])
        saved = json.loads((self.state / 'russetleaf' / 'console-notified.json').read_text())
        self.assertEqual(saved['first_decision'], '1. Brief 300')
        self.assertEqual(saved['ssh'], 'open')
        self.assertEqual(list(saved['needs_you']), ['s1:a1'])

    def test_each_new_event_notifies_once(self):
        self.decisions('Brief 300')
        self.waiting([])
        self.mod.notify_check(NOW)
        self.decisions('Brief 301')
        self.waiting(['a1'])
        self.stops = ['five-hour:1798510000']
        self.ssh_code = 255
        self.mod.notify_check(NOW)
        sent = self.sent()
        summaries = [c[3] for c in sent]
        self.assertEqual(summaries, ['RussetLeaf: usage stop', 'RussetLeaf: SSH connection closed',
                                     'RussetLeaf: new first decision', 'RussetLeaf: an agent needs you'])
        self.assertEqual(sent[0][2], '--urgency=critical')
        self.assertEqual(sent[2][4], '1. Brief 301')
        self.assertEqual(sent[3][4], 'Task a1 (a refused command)')
        self.mod.notify_check(NOW + 5)
        self.assertEqual(len(self.sent()), 4)

    def test_nothing_is_sent_while_pane_1_is_on_screen_and_the_event_is_not_sent_later(self):
        self.decisions('Brief 300')
        self.mod.notify_check(NOW)
        self.on_screen = True
        self.decisions('Brief 301')
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])
        self.on_screen = False
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])

    def test_pane_1_is_looked_for_on_the_consoles_own_tmux_server(self):
        self.mod.claude_pane_on_screen()
        tmux = [c for c, _ in self.calls if c[0] == 'tmux']
        self.assertEqual(len(tmux), 1)
        self.assertEqual(tmux[0][1:5], ['-L', 'rl-console', 'list-panes', '-t'])
        self.assertEqual(tmux[0][5], '=rl-console:work')

    def test_no_session_or_no_tmux_counts_as_not_on_screen(self):
        self.mod.run_quiet = lambda command, env=None: (None, '') if command[0] == 'tmux' else (0, '')
        self.assertFalse(self.mod.claude_pane_on_screen())
        self.mod.run_quiet = lambda command, env=None: (0, '0 1 1 1 claude\n')
        self.assertFalse(self.mod.claude_pane_on_screen())  # no client attached
        self.mod.run_quiet = lambda command, env=None: (0, '1 0 1 1 claude\n')
        self.assertFalse(self.mod.claude_pane_on_screen())  # the shell window is current
        self.mod.run_quiet = lambda command, env=None: (0, '2 1 1 1 claude\n')
        self.assertTrue(self.mod.claude_pane_on_screen())

    def test_the_ssh_connection_notifies_only_on_closing(self):
        self.ssh_code = 255
        self.mod.notify_check(NOW)
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])  # closed from the start: no change seen
        self.ssh_code = 0
        self.mod.notify_check(NOW)
        self.ssh_code = 255
        self.mod.notify_check(NOW)
        self.assertEqual([c[3] for c in self.sent()], ['RussetLeaf: SSH connection closed'])

    def test_an_ssh_state_that_cannot_be_read_keeps_the_saved_one(self):
        self.mod.notify_check(NOW)
        self.ssh_code = None
        self.mod.notify_check(NOW)
        saved = json.loads((self.state / 'russetleaf' / 'console-notified.json').read_text())
        self.assertEqual(saved['ssh'], 'open')
        self.ssh_code = 255
        self.mod.notify_check(NOW)
        self.assertEqual(len(self.sent()), 1)

    def test_the_ssh_closing_is_a_normal_notification(self):
        self.mod.notify_check(NOW)
        self.ssh_code = 255
        self.mod.notify_check(NOW)
        sent = self.sent()
        self.assertEqual([c[3] for c in sent], ['RussetLeaf: SSH connection closed'])
        self.assertEqual(sent[0][2], '--urgency=normal')

    def test_an_edit_to_the_first_items_details_is_not_a_new_first_decision(self):
        self.write_state('open-items.md', '## Decisions\n\n0a1n. **Brief 300: the agent push App.** '
                                          'Estimate 5 min, waited 1 h.\n')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n0a1n. **Brief 300: the agent push App.** '
                                          'Estimate 10 min, waited 2 h.\n')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n0a1n. I1-213 built: the plan lock, waited 1 h\n')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n0a1n. I1-213 built: the plan lock, waited 3 h\n')
        self.mod.notify_check(NOW)
        self.assertEqual([c[3] for c in self.sent()], ['RussetLeaf: new first decision'])
        self.assertEqual(self.sent()[0][4], '0a1n. I1-213 built: the plan lock, waited 1 h')

    def test_a_new_item_under_a_reused_marker_is_a_new_first_decision(self):
        # open-items.md reuses markers ("0a1b." twice) and headlines start with the same word
        self.write_state('open-items.md', '## Decisions\n\n0a1b. SECURITY: brief 300, the agent push App, '
                                          'estimate 5 min\n')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n0a1b. SECURITY: brief 301, the console launcher '
                                          'install, estimate 5 min\n')
        self.mod.notify_check(NOW)
        self.assertEqual([c[3] for c in self.sent()], ['RussetLeaf: new first decision'])
        self.assertIn('brief 301', self.sent()[0][4])

    def test_a_reworded_estimate_is_not_a_new_first_decision(self):
        self.write_state('open-items.md', '## Decisions\n\n0a1b. SECURITY: brief 300 (operator 5 min, '
                                          'unblocks 1.5 agent hours), waited 40 minutes\n')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n0a1b. SECURITY: brief 300 (operator 10 min, '
                                          'unblocks 2 agent hours), waited 3 h\n')
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])

    def test_the_decision_key(self):
        key = self.mod.decision_key
        self.assertEqual(key('0a1n. **Brief 300.** Estimate 5 min'), '0a1n. Brief 300. Estimate')
        self.assertEqual(key('1. Brief 300'), '1. Brief 300')
        self.assertEqual(key('0a1d. I1-213 built: infra branch, waited 2 h'),
                         key('0a1d. I1-213 built: infra branch, waited 25 hours'))
        self.assertEqual(key('3. Merge #1128 (~1.5 h, waited 2h)'), key('3. Merge #1128 (~2 h, waited 90 min)'))
        self.assertEqual(key('4. Brief 300, 2-3 agent hours'), key('4. Brief 300, 1 agent hour'))
        self.assertEqual(len(key('2. ' + 'x' * 200)), len('2. ') + 80)
        self.assertNotEqual(key('0a1b. SECURITY: brief 300'), key('0a1b. SECURITY: brief 301'))
        self.assertNotEqual(key('1. Brief 300'), key('2. Brief 300'))
        self.assertEqual(key('5. Brief 300 on 4 hosts'), '5. Brief 300 on 4 hosts')
        self.assertIsNone(key(None))

    def test_a_state_saved_without_the_key_is_keyed_from_its_text(self):
        self.write_state('console-notified.json', {'version': 1, 'usage_stops': [], 'ssh': 'open',
                                                   'first_decision': '1. Brief 300, waited 1 h', 'needs_you': {}})
        self.decisions('Brief 300, waited 2 h')
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])

    def test_a_first_decision_of_none_is_not_sent(self):
        self.decisions('Brief 300')
        self.mod.notify_check(NOW)
        self.write_state('open-items.md', '## Decisions\n\n1. None\n')
        self.mod.notify_check(NOW)
        self.assertEqual(self.sent(), [])

    def test_needs_you_in_recent_notifies_once_and_a_move_from_tasks_is_not_new(self):
        def write(tasks, recent):
            self.write_state('background-tasks.json', {'version': 2, 'sessions': {
                's1': {'saved_at': NOW, 'tasks': tasks, 'recent': recent}}})
        entry = {'id': 'a1', 'type': 'subagent', 'description': 'Task a1', 'attention': 'needs_you',
                 'attention_reason': 'a permission prompt'}
        write([], [])
        self.mod.notify_check(NOW)
        write([entry], [])
        self.mod.notify_check(NOW)
        write([], [dict(entry, ended_at=NOW - 60)])
        self.mod.notify_check(NOW)
        write([], [dict(entry, ended_at=NOW - 60), dict(entry, id='b2', description='Task b2', ended_at=NOW - 30)])
        self.mod.notify_check(NOW)
        self.assertEqual([c[4] for c in self.sent()], ['Task a1 (a permission prompt)',
                                                       'Task b2 (a permission prompt)'])

    def test_a_failed_notification_is_reported(self):
        self.decisions('Brief 300')
        self.mod.notify_check(NOW)
        self.decisions('Brief 301')
        self.notify_code = 1
        self.assertIn('could not be sent', self.mod.notify_check(NOW))

    def test_the_session_bus_is_named_when_tmux_gave_none(self):
        runtime = Path(self.tmp.name) / 'run'
        runtime.mkdir()
        (runtime / 'bus').touch()
        os.environ.pop('DBUS_SESSION_BUS_ADDRESS', None)
        os.environ['XDG_RUNTIME_DIR'] = str(runtime)
        self.assertEqual(self.mod.notify_env()['DBUS_SESSION_BUS_ADDRESS'], f'unix:path={runtime}/bus')
        os.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:path=/elsewhere'
        self.assertEqual(self.mod.notify_env()['DBUS_SESSION_BUS_ADDRESS'], 'unix:path=/elsewhere')

    def test_the_test_notification(self):
        with mock.patch('sys.stdout', new=io.StringIO()) as out:
            self.assertEqual(self.mod.notify_test(), 0)
        self.assertIn('Test notification sent', out.getvalue())
        self.assertEqual(self.sent()[0][-2], 'RussetLeaf: console notifications work')

    def test_usage_stops_come_from_should_stop(self):
        mod = load_module(str(self.state), str(self.home))
        fake = mock.Mock()
        fake.should_stop.return_value = [('five-hour', 1798510000, 0, 'why')]
        mod.usage = fake
        self.assertEqual(mod.usage_stops(NOW), ['five-hour:1798510000'])
        fake.should_stop.side_effect = ValueError('broken')
        self.assertEqual(mod.usage_stops(NOW), [])


class OpenItemsTest(ConsoleTest):
    def test_wrap_indents_list_continuations(self):
        lines = self.mod.wrap_text('12. ' + 'word ' * 20 + '\n\nplain', 30)
        self.assertTrue(lines[0].startswith('12. word'))
        self.assertTrue(lines[1].startswith('    word'))
        self.assertIn('', lines)
        self.assertEqual(lines[-1], 'plain')
        self.assertTrue(all(len(x) <= 30 for x in lines))

    def test_clamp_top_never_runs_past_the_end(self):
        self.assertEqual(self.mod.clamp_top(95, 100, 10), 90)
        self.assertEqual(self.mod.clamp_top(-3, 100, 10), 0)
        self.assertEqual(self.mod.clamp_top(5, 4, 10), 0)

    def test_scroll_keys_and_wheel(self):
        scroll = self.mod.scroll
        self.assertEqual(scroll(10, curses.KEY_DOWN, 20, 100), 11)
        self.assertEqual(scroll(10, ord('k'), 20, 100), 9)
        self.assertEqual(scroll(10, curses.KEY_NPAGE, 20, 100), 29)
        self.assertEqual(scroll(10, ord('b'), 20, 100), 0)
        self.assertEqual(scroll(10, ord('G'), 20, 100), 80)
        self.assertEqual(scroll(10, ord('g'), 20, 100), 0)
        self.assertEqual(scroll(10, 'wheel-down', 20, 100), 13)
        self.assertEqual(scroll(79, 'wheel-down', 20, 100), 80)
        self.assertIsNone(scroll(10, ord('q'), 20, 100))

    def test_q_quits(self):
        self.assertTrue(self.mod.is_quit(ord('q')))
        self.assertTrue(self.mod.is_quit(ord('Q')))
        self.assertFalse(self.mod.is_quit(ord('j')))
        self.assertFalse(self.mod.is_quit(-1))

    def test_viewer_returns_0_on_q(self):
        path = self.write_state('open-items.md', '# Open items\n\n' + 'line\n' * 50)

        class Screen:
            def __init__(self):
                self.keys = [ord('j'), -1, ord('q')]
                self.drawn = []

            def getmaxyx(self):
                return (10, 60)

            def timeout(self, ms):
                pass

            def erase(self):
                pass

            def addnstr(self, y, x, text, n, *attr):
                self.drawn.append(text)

            def refresh(self):
                pass

            def getch(self):
                return self.keys.pop(0)

        screen = Screen()
        with mock.patch.object(self.mod.curses, 'curs_set'), mock.patch.object(self.mod.curses, 'use_default_colors'), \
                mock.patch.object(self.mod.curses, 'mousemask'):
            self.assertEqual(self.mod.viewer(screen, path, 1.0), 0)
        self.assertTrue(any(text.startswith(' q quits · prefix+z zooms') for text in screen.drawn))
        self.assertEqual(screen.keys, [])

    def test_file_key_changes_when_the_file_is_replaced(self):
        path = self.write_state('open-items.md', 'one\n')
        before = self.mod.file_key(path)
        temp = path.with_suffix('.tmp')
        temp.write_text('two\n', encoding='utf-8')
        os.replace(temp, path)
        self.assertNotEqual(self.mod.file_key(path), before)
        path.unlink()
        self.assertIsNone(self.mod.file_key(path))

    def test_once_prints_the_file(self):
        self.write_state('open-items.md', '# Open items\n\n## Decisions\n\nNone\n')
        env = {**os.environ, 'XDG_STATE_HOME': str(self.state)}
        res = subprocess.run([sys.executable, str(TOOL), 'openitems', '--once'], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('## Decisions', res.stdout)

    def test_missing_file_says_no_data(self):
        env = {**os.environ, 'XDG_STATE_HOME': str(self.state)}
        res = subprocess.run([sys.executable, str(TOOL), 'openitems'], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('no data yet', res.stdout)


class CommandLineTest(ConsoleTest):
    def test_bad_subcommand_exits_2(self):
        res = subprocess.run([sys.executable, str(TOOL), 'bogus'], stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(res.returncode, 2)

    def test_agents_runs_and_reads_no_more_than_the_state(self):
        env = {**os.environ, 'XDG_STATE_HOME': str(self.state), 'COLUMNS': '60'}
        start = time.monotonic()
        res = subprocess.run([sys.executable, str(TOOL), 'agents'], env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn('no data yet', res.stdout)
        self.assertLess(time.monotonic() - start, 15)


if __name__ == '__main__':
    unittest.main()
