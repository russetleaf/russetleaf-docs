# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_tasks_hook.py: the running work it writes from background_tasks."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_tasks_hook as tasks_hook  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / 'claude_tasks_hook.py'
NOW = 1798500000  # 2026-12-28 18:20 New York


def stop_input(event='Stop', session='s-main-0001', **extra):
    """A hook input with a running agent, a running shell (with its command) and a finished agent."""
    tasks = [{'id': 'a1', 'type': 'subagent', 'status': 'running', 'description': 'Build | 6.1',
              'agent_type': 'prep'},
             {'id': 'b1', 'type': 'shell', 'status': 'running', 'description': 'wait', 'command': 'sleep 9'},
             {'id': 'a2', 'type': 'subagent', 'status': 'completed', 'description': 'done', 'agent_type': 'x'}]
    return dict({'hook_event_name': event, 'session_id': session, 'background_tasks': tasks}, **extra)


class StateTestCase(unittest.TestCase):
    """Each test writes into its own temporary state folder, never ~/.local/state."""

    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        patcher = mock.patch.dict(os.environ, {'XDG_STATE_HOME': self.home.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.state = Path(self.home.name) / 'russetleaf'
        self.tasks_file = self.state / tasks_hook.TASKS_FILE
        self.status = self.state / tasks_hook.STATUS_FILE

    def saved(self):
        return json.loads(self.tasks_file.read_text(encoding='utf-8'))

    def ids(self, session='s-main-0001'):
        return [task['id'] for task in self.saved()['sessions'][session]['tasks']]


class StateDirTest(StateTestCase):

    def test_reads_xdg_state_home_on_each_call(self):
        self.assertEqual(tasks_hook.state_dir(), self.state)
        with mock.patch.dict(os.environ, {'XDG_STATE_HOME': ''}):
            self.assertEqual(tasks_hook.state_dir(), Path.home() / '.local' / 'state' / 'russetleaf')


class RunningTasksTest(unittest.TestCase):

    def test_none_without_a_list(self):
        for data in ({}, {'background_tasks': None}, {'background_tasks': {'id': 'a1'}}, {'background_tasks': 'x'}):
            self.assertIsNone(tasks_hook.running_tasks(data), data)

    def test_an_empty_list_is_kept_as_empty(self):
        self.assertEqual(tasks_hook.running_tasks({'background_tasks': []}), [])

    def test_final_statuses_and_entries_that_are_not_objects_are_left_out(self):
        tasks = [{'id': f'f{n}', 'type': 'subagent', 'status': status}
                 for n, status in enumerate(['completed', 'FAILED', 'Killed', 'stopped'])]
        tasks += ['text', 7, None, {'id': 'r1', 'type': 'subagent', 'status': 'running'},
                  {'id': 'p1', 'type': 'shell'}]
        self.assertEqual([task['id'] for task in tasks_hook.running_tasks({'background_tasks': tasks})],
                         ['r1', 'p1'])

    def test_only_the_kept_fields_as_strings(self):
        task = {'id': 5, 'type': 'shell', 'status': 'running', 'description': None, 'command': 'cat secret',
                'agent_type': 'x', 'output_file': '/tmp/out'}
        self.assertEqual(tasks_hook.running_tasks({'background_tasks': [task]}),
                         [{'id': '5', 'type': 'shell', 'status': 'running', 'agent_type': 'x'}])

    def test_subagent_stop_leaves_out_the_stopping_agent(self):
        kept = tasks_hook.running_tasks(stop_input('SubagentStop', agent_id='a1'))
        self.assertEqual([task['id'] for task in kept], ['b1'])

    def test_the_agent_id_is_ignored_on_stop(self):
        kept = tasks_hook.running_tasks(stop_input('Stop', agent_id='a1'))
        self.assertEqual([task['id'] for task in kept], ['a1', 'b1'])

    def test_a_numeric_agent_id_matches_its_string(self):
        data = {'hook_event_name': 'SubagentStop', 'agent_id': 12,
                'background_tasks': [{'id': '12', 'status': 'running'}, {'id': 13, 'status': 'running'}]}
        self.assertEqual(tasks_hook.running_tasks(data), [{'id': '13', 'status': 'running'}])


class WriteAtomicTest(StateTestCase):

    def test_creates_the_folder_and_leaves_no_temporary_file(self):
        target = self.state / 'deep' / 'file.txt'
        tasks_hook.write_atomic(target, 'one\n')
        tasks_hook.write_atomic(target, 'two\n')
        self.assertEqual(target.read_text(encoding='utf-8'), 'two\n')
        self.assertEqual(os.listdir(target.parent), ['file.txt'])


class UpdateTasksTest(StateTestCase):

    def test_writes_the_json_without_commands(self):
        tasks_hook.handle(stop_input(), NOW)
        saved = self.saved()
        self.assertEqual(saved['version'], 1)
        entry = saved['sessions']['s-main-0001']
        self.assertEqual((entry['saved_at'], entry['event']), (NOW, 'Stop'))
        self.assertEqual(self.ids(), ['a1', 'b1'])
        self.assertNotIn('sleep 9', self.tasks_file.read_text(encoding='utf-8'))

    def test_sessions_kept_apart_and_stale_ones_dropped(self):
        tasks_hook.handle(stop_input(session='old'), NOW - tasks_hook.STALE_AFTER - 1)
        tasks_hook.handle(stop_input(session='edge'), NOW - tasks_hook.STALE_AFTER)
        tasks_hook.handle(stop_input(session='other'), NOW - 60)
        tasks_hook.handle(stop_input(), NOW)
        self.assertEqual(sorted(self.saved()['sessions']), ['edge', 'other', 's-main-0001'])

    def test_the_same_session_is_replaced(self):
        tasks_hook.handle(stop_input(), NOW - 60)
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        self.assertEqual(self.saved()['sessions']['s-main-0001'], {'saved_at': NOW, 'event': 'Stop', 'tasks': []})

    def test_a_session_without_an_id_is_unknown(self):
        tasks_hook.handle({'background_tasks': []}, NOW)
        self.assertEqual(self.saved()['sessions'], {'unknown': {'saved_at': NOW, 'event': '', 'tasks': []}})

    def test_an_unreadable_or_malformed_file_starts_again(self):
        self.state.mkdir(parents=True)
        bad_sessions = {'version': 1, 'sessions': {
            'no-time': {'tasks': []}, 'text-time': {'saved_at': 'now'}, 'not-object': 3,
            'good': {'saved_at': NOW - 5, 'tasks': []}}}
        for text in ('not json', '[1, 2]', json.dumps({'sessions': []}), json.dumps(bad_sessions)):
            self.tasks_file.write_text(text, encoding='utf-8')
            tasks_hook.handle(stop_input(), NOW)
            expected = ['good', 's-main-0001'] if 'good' in text else ['s-main-0001']
            self.assertEqual(sorted(self.saved()['sessions']), expected, text)


class CellTest(unittest.TestCase):

    def test_escapes_pipes_collapses_space_and_fills_empty(self):
        self.assertEqual(tasks_hook.cell('a | b\n\tc'), 'a \\| b c')
        self.assertEqual(tasks_hook.cell(''), '-')
        self.assertEqual(tasks_hook.cell('   '), '-')
        self.assertEqual(tasks_hook.cell(12), '12')


class RunningSectionTest(unittest.TestCase):

    def test_none_when_no_session_has_a_task(self):
        lines = tasks_hook.running_section({'s1': {'tasks': []}, 's2': {}}, 'SubagentStop', NOW)
        self.assertIn('at 2026-12-28 18:20 New York, from the SubagentStop hook', lines[1])
        self.assertEqual(lines[-2:], ['None.', ''])

    def test_an_empty_event_reads_stop(self):
        self.assertIn('from the stop hook', tasks_hook.running_section({}, '', NOW)[1])

    def test_rows_sorted_by_session_with_short_ids(self):
        sessions = {'zz-second-session': {'tasks': [{'id': 'b1', 'type': 'shell'}]},
                    'aa-first-session': {'tasks': [{'id': 'a1', 'type': 'subagent', 'agent_type': 'prep',
                                                    'description': 'Build'}]}}
        lines = tasks_hook.running_section(sessions, 'Stop', NOW)
        self.assertEqual(lines[3:], [
            '| Session | Type | Agent type | Description | ID |', '| :- | :- | :- | :- | :- |',
            '| aa-first | subagent | prep | Build | a1 |', '| zz-secon | shell | - | - | b1 |', ''])


class ReplaceSectionTest(unittest.TestCase):

    BODY = ['', 'new body', '']

    def test_replaces_up_to_the_next_heading_of_level_two_or_higher(self):
        text = ('# Agents status\n\n## Running\n\nold row\n\n### Detail\n\nold detail\n\n'
                '## Finished\n\n- report link\n')
        self.assertEqual(tasks_hook.replace_section(text, self.BODY),
                         '# Agents status\n\n## Running\n\nnew body\n\n## Finished\n\n- report link\n')

    def test_a_level_one_heading_also_ends_the_section(self):
        text = '## running now\n\nold\n# Next\n'
        self.assertEqual(tasks_hook.replace_section(text, self.BODY), '## running now\n\nnew body\n\n# Next\n')

    def test_a_section_at_the_end_of_the_file(self):
        text = '# Agents status\n\n## Queued\n\n- q\n\n## Running\n\nold\n\n\n'
        self.assertEqual(tasks_hook.replace_section(text, self.BODY),
                         '# Agents status\n\n## Queued\n\n- q\n\n## Running\n\nnew body\n')

    def test_a_heading_that_only_starts_with_running_is_not_the_section(self):
        text = '# Agents status\n\n## Runningmate\n\nkeep\n'
        self.assertEqual(tasks_hook.replace_section(text, self.BODY),
                         '# Agents status\n\n## Running\n\nnew body\n\n## Runningmate\n\nkeep\n')

    def test_adds_the_section_after_the_title(self):
        text = '# Agents status\n\n\n## Finished\n\n- x\n'
        self.assertEqual(tasks_hook.replace_section(text, self.BODY),
                         '# Agents status\n\n## Running\n\nnew body\n\n## Finished\n\n- x\n')

    def test_adds_the_section_at_the_top_without_a_title(self):
        self.assertEqual(tasks_hook.replace_section('\n\n## Finished\n', self.BODY),
                         '## Running\n\nnew body\n\n## Finished\n')
        self.assertEqual(tasks_hook.replace_section('', self.BODY), '## Running\n\nnew body\n')


class UpdateStatusTest(StateTestCase):

    def test_replaces_only_the_running_section(self):
        self.state.mkdir(parents=True)
        self.status.write_text('# Agents status\n\n## Running\n\nold row\n\n### Detail\n\nold detail\n\n'
                               '## Finished\n\n- report link\n', encoding='utf-8')
        tasks_hook.handle(stop_input(), NOW)
        text = self.status.read_text(encoding='utf-8')
        self.assertNotIn('old row', text)
        self.assertNotIn('old detail', text)
        self.assertIn('## Finished\n\n- report link\n', text)
        self.assertIn('| s-main-0 | subagent | prep | Build \\| 6.1 | a1 |', text)
        self.assertIn('| s-main-0 | shell | - | wait | b1 |', text)
        self.assertNotIn('| a2 |', text)
        self.assertIn('at 2026-12-28 18:20 New York, from the Stop hook', text)

    def test_adds_the_section_and_says_none(self):
        self.state.mkdir(parents=True)
        self.status.write_text('# Agents status\n\n## Finished\n\n- x\n', encoding='utf-8')
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        text = self.status.read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# Agents status\n\n## Running\n'))
        self.assertIn('None.\n\n## Finished', text)

    def test_a_missing_file_is_created_with_a_title(self):
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        text = self.status.read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# Agents status\n\n## Running\n\nWritten by `tools/claude_tasks_hook.py`'))
        self.assertTrue(text.endswith('None.\n'))

    def test_other_sessions_appear_in_the_table(self):
        tasks_hook.handle(stop_input(session='other-session'), NOW - 60)
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        text = self.status.read_text(encoding='utf-8')
        self.assertIn('| other-se | subagent | prep |', text)
        self.assertNotIn('None.', text)


class HandleTest(StateTestCase):

    def test_nothing_written_without_the_list(self):
        tasks_hook.handle({'hook_event_name': 'Stop', 'session_id': 's1'}, NOW)
        self.assertFalse(self.state.exists())


class MainTest(StateTestCase):

    def run_hook(self, stdin):
        return subprocess.run([sys.executable, str(SCRIPT)], input=stdin, capture_output=True, text=True,
                              env=dict(os.environ, XDG_STATE_HOME=self.home.name), timeout=30)

    def test_prints_nothing_and_exits_0(self):
        for stdin in ('', 'not json', '[1, 2]', '"text"', json.dumps(stop_input())):
            done = self.run_hook(stdin)
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, '', ''), stdin)
        self.assertEqual(self.ids(), ['a1', 'b1'])

    def test_input_that_is_not_an_object_writes_nothing(self):
        self.run_hook('[{"background_tasks": []}]')
        self.assertFalse(self.state.exists())

    def test_a_failure_is_swallowed(self):
        with mock.patch.object(tasks_hook, 'handle', side_effect=OSError('disk full')), \
                mock.patch.object(sys, 'stdin', mock.Mock(read=lambda *a: json.dumps(stop_input()))):
            self.assertEqual(tasks_hook.main(), 0)


if __name__ == '__main__':
    unittest.main()
