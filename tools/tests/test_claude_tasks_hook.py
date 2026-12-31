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
        self.assertEqual(saved['version'], 2)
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
        self.assertEqual(self.saved()['sessions']['s-main-0001'],
                         {'saved_at': NOW, 'event': 'Stop', 'tasks': [], 'recent': [], 'ended_first': {}})

    def test_a_session_without_an_id_is_unknown(self):
        tasks_hook.handle({'background_tasks': []}, NOW)
        self.assertEqual(self.saved()['sessions'],
                         {'unknown': {'saved_at': NOW, 'event': '', 'tasks': [], 'recent': [], 'ended_first': {}}})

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
            '| Session | Type | Agent type | Description | Attention | ID |', '| :- | :- | :- | :- | :- | :- |',
            '| aa-first | subagent | prep | Build | - | a1 |', '| zz-secon | shell | - | - | - | b1 |', ''])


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
        self.assertIn('| s-main-0 | subagent | prep | Build \\| 6.1 | - | a1 |', text)
        self.assertIn('| s-main-0 | shell | - | wait | - | b1 |', text)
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


def event(name, agent='a1', session='s-main-0001', **extra):
    """A hook input for one event fired inside an agent (or in the main session when agent is None)."""
    data = {'hook_event_name': name, 'session_id': session}
    if agent is not None:
        data.update(agent_id=agent, agent_type='prep')
    return dict(data, **extra)


class AttentionTest(StateTestCase):
    """The version 2 fields: attention on tasks, recent entries and the marker files."""

    def task(self, task_id='a1', session='s-main-0001'):
        return next(task for task in self.saved()['sessions'][session]['tasks'] if task['id'] == task_id)

    def recent(self, session='s-main-0001'):
        return self.saved()['sessions'][session]['recent']

    def marker(self, agent='a1'):
        return self.state / tasks_hook.NEEDS_DIR / f'{agent}.json'

    def test_every_task_has_both_fields_null_by_default(self):
        tasks_hook.handle(stop_input(), NOW)
        for task in self.saved()['sessions']['s-main-0001']['tasks']:
            self.assertEqual((task['attention'], task['attention_reason']), (None, None), task)

    def test_a_permission_request_in_an_agent_marks_it_needs_you_without_the_command(self):
        tasks_hook.handle(stop_input(), NOW - 30)
        tasks_hook.handle(event('PermissionRequest', tool_name='Bash',
                                tool_input={'command': 'git push --force origin main'}), NOW)
        task = self.task()
        self.assertEqual((task['attention'], task['attention_reason']),
                         ('needs_you', 'waiting for a permission prompt: Bash'))
        self.assertEqual((self.task('b1')['attention']), None)
        self.assertNotIn('git push', self.tasks_file.read_text(encoding='utf-8'))
        self.assertNotIn('git push', self.marker().read_text(encoding='utf-8'))
        self.assertEqual(self.saved()['sessions']['s-main-0001']['saved_at'], NOW - 30)
        self.assertIn('needs you: waiting for a permission prompt: Bash', self.status.read_text(encoding='utf-8'))

    def test_the_next_tool_call_of_the_agent_clears_the_prompt(self):
        tasks_hook.handle(stop_input(), NOW - 30)
        tasks_hook.handle(event('PermissionRequest', tool_name='Bash'), NOW - 20)
        tasks_hook.handle(event('PostToolUse', agent='other', tool_name='Read'), NOW - 10)
        self.assertEqual(self.task()['attention'], 'needs_you')
        tasks_hook.handle(event('PostToolUseFailure', tool_name='Bash'), NOW)
        self.assertEqual((self.task()['attention'], self.task()['attention_reason']), (None, None))
        self.assertFalse(self.marker().exists())

    def test_a_tool_call_with_no_marker_writes_nothing(self):
        tasks_hook.handle(event('PostToolUse', tool_name='Read'), NOW)
        tasks_hook.handle(event('PostToolUse', agent=None, tool_name='Read'), NOW)
        self.assertFalse(self.state.exists())

    def test_events_in_the_main_session_mark_nothing(self):
        for name in ('PermissionRequest', 'PermissionDenied', 'StopFailure'):
            tasks_hook.handle(event(name, agent=None, tool_name='Bash', error='rate_limit'), NOW)
        self.assertFalse(self.state.exists())

    def test_a_refusal_stays_until_the_agent_stops_and_then_is_recent(self):
        tasks_hook.handle(stop_input(), NOW - 60)
        tasks_hook.handle(event('PermissionDenied', tool_name='Bash', reason='[Destructive]'), NOW - 50)
        tasks_hook.handle(event('PostToolUse', tool_name='Read'), NOW - 40)
        self.assertEqual(self.task()['attention_reason'], 'auto mode refused a Bash call')
        tasks_hook.handle(stop_input('SubagentStop', agent_id='a1'), NOW)
        self.assertEqual(self.ids(), ['b1'])
        self.assertEqual(self.recent(), [{
            'id': 'a1', 'type': 'subagent', 'status': 'stopped', 'agent_type': 'prep',
            'description': 'Build | 6.1', 'attention': 'needs_you',
            'attention_reason': 'auto mode refused a Bash call', 'ended_at': NOW}])
        self.assertFalse(self.marker().exists())
        self.assertIn('Ended in the last 60 minutes needing attention:', self.status.read_text(encoding='utf-8'))

    def test_a_waiting_prompt_shows_before_a_refusal(self):
        tasks_hook.handle(event('PermissionDenied', tool_name='Bash'), NOW - 20)
        tasks_hook.handle(event('PermissionRequest', tool_name='Write'), NOW - 10)
        self.assertEqual(self.task()['attention_reason'], 'waiting for a permission prompt: Write')
        tasks_hook.handle(event('PostToolUse', tool_name='Write'), NOW)
        self.assertEqual(self.task()['attention_reason'], 'auto mode refused a Bash call')

    def test_an_agent_not_yet_in_the_list_is_added(self):
        tasks_hook.handle(event('PermissionRequest', agent='new-1', tool_name='Edit'), NOW)
        entry = self.saved()['sessions']['s-main-0001']
        self.assertEqual(entry['saved_at'], NOW)
        self.assertEqual(entry['tasks'], [{'id': 'new-1', 'type': 'subagent', 'status': 'running',
                                           'agent_type': 'prep', 'attention': 'needs_you',
                                           'attention_reason': 'waiting for a permission prompt: Edit'}])

    def test_a_stopping_agent_without_a_mark_is_not_recent(self):
        tasks_hook.handle(stop_input('SubagentStop', agent_id='a1'), NOW)
        self.assertEqual(self.recent(), [])

    def test_failed_and_killed_tasks_are_recent_errors_and_others_dropped(self):
        data = stop_input()
        data['background_tasks'] += [
            {'id': 'f1', 'type': 'subagent', 'status': 'Failed', 'description': 'six', 'agent_type': 'prep'},
            {'id': 'k1', 'type': 'shell', 'status': 'killed', 'description': 'k', 'command': 'rm -rf x'}]
        tasks_hook.handle(data, NOW)
        self.assertEqual(self.ids(), ['a1', 'b1'])
        recent = {item['id']: item for item in self.recent()}
        self.assertEqual(sorted(recent), ['f1', 'k1'])
        self.assertEqual((recent['f1']['attention'], recent['f1']['attention_reason']), ('error', 'ended failed'))
        self.assertEqual(recent['k1']['attention_reason'], 'ended killed')
        self.assertNotIn('rm -rf', self.tasks_file.read_text(encoding='utf-8'))

    def test_recent_entries_last_sixty_minutes_and_are_kept_across_stops(self):
        data = dict(stop_input(), background_tasks=[{'id': 'f1', 'type': 'subagent', 'status': 'failed'}])
        tasks_hook.handle(data, NOW - tasks_hook.RECENT_FOR)
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        self.assertEqual([item['id'] for item in self.recent()], ['f1'])
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW + 1)
        self.assertEqual(self.recent(), [])

    def test_one_recent_entry_per_id_the_first_seen_newest_first(self):
        failed = {'id': 'f1', 'type': 'subagent', 'status': 'failed'}
        tasks_hook.handle(dict(stop_input(), background_tasks=[failed]), NOW - 20)
        tasks_hook.handle(dict(stop_input(), background_tasks=[dict(failed, id='f2')]), NOW - 10)
        tasks_hook.handle(dict(stop_input(), background_tasks=[dict(failed, status='killed')]), NOW)
        self.assertEqual([(item['id'], item['attention_reason'], item['ended_at']) for item in self.recent()],
                         [('f2', 'ended failed', NOW - 10), ('f1', 'ended failed', NOW - 20)])

    def test_a_failed_task_still_listed_keeps_its_first_end_time(self):
        # Review of #1129: the 60 minutes run from the first sighting, not the last, and a task
        # a list still holds does not come back once they are over.
        data = dict(stop_input(), background_tasks=[{'id': 'f1', 'type': 'subagent', 'status': 'failed'}])
        tasks_hook.handle(data, NOW - tasks_hook.RECENT_FOR)
        tasks_hook.handle(data, NOW - 60)
        self.assertEqual([item['ended_at'] for item in self.recent()], [NOW - tasks_hook.RECENT_FOR])
        tasks_hook.handle(data, NOW + 1)
        self.assertEqual(self.recent(), [])
        self.assertEqual(self.saved()['sessions']['s-main-0001']['ended_first'], {'f1': NOW - tasks_hook.RECENT_FOR})

    def test_a_failed_task_still_listed_after_stale_after_does_not_return(self):
        # Re-review of #1129: the first end time is kept while a list holds the task, past
        # STALE_AFTER, so the task does not come back to recent for another 60 minutes.
        data = dict(stop_input(), background_tasks=[{'id': 'f1', 'type': 'subagent', 'status': 'failed'}])
        start = NOW - tasks_hook.STALE_AFTER - 10
        tasks_hook.handle(data, start)
        for when in range(start + 3600, NOW, 3600):
            tasks_hook.handle(data, when)
        tasks_hook.handle(data, NOW)
        self.assertEqual(self.recent(), [])
        self.assertEqual(self.saved()['sessions']['s-main-0001']['ended_first'], {'f1': start})

    def test_an_end_time_no_list_holds_is_dropped_after_stale_after(self):
        data = dict(stop_input(), background_tasks=[{'id': 'f1', 'type': 'subagent', 'status': 'failed'}])
        tasks_hook.handle(data, NOW - tasks_hook.STALE_AFTER - 10)
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW - tasks_hook.STALE_AFTER)
        self.assertIn('f1', self.saved()['sessions']['s-main-0001']['ended_first'])
        tasks_hook.handle(dict(stop_input(), background_tasks=[]), NOW)
        self.assertEqual(self.saved()['sessions']['s-main-0001']['ended_first'], {})

    def test_an_end_time_is_kept_by_an_event_without_a_list(self):
        self.assertEqual(tasks_hook.first_ended({'f1': NOW - tasks_hook.STALE_AFTER - 10}, [], NOW),
                         ({'f1': NOW - tasks_hook.STALE_AFTER - 10}, []))
        self.assertEqual(tasks_hook.first_ended({'f1': NOW - tasks_hook.STALE_AFTER - 10}, [], NOW, set()),
                         ({}, []))

    def test_a_stop_failure_keeps_the_first_end_time_too(self):
        tasks_hook.handle(event('StopFailure', error='rate_limit'), NOW - 30)
        tasks_hook.handle(event('StopFailure', error='server_error'), NOW)
        self.assertEqual([(item['ended_at'], item['attention_reason']) for item in self.recent()],
                         [(NOW - 30, 'API error: rate_limit')])

    def test_a_stop_failure_in_an_agent_is_a_recent_error(self):
        tasks_hook.handle(stop_input(), NOW - 30)
        tasks_hook.handle(event('PermissionRequest', tool_name='Bash'), NOW - 20)
        tasks_hook.handle(event('StopFailure', error='rate_limit', last_assistant_message='API Error: x'), NOW)
        self.assertEqual(self.ids(), ['b1'])
        self.assertEqual(self.recent()[0]['attention_reason'], 'API error: rate_limit')
        self.assertEqual(self.recent()[0]['attention'], 'error')
        self.assertFalse(self.marker().exists())

    def test_a_subagent_stop_without_a_list_still_records_and_removes_the_mark(self):
        tasks_hook.handle(stop_input(), NOW - 30)
        tasks_hook.handle(event('PermissionDenied', tool_name='Bash'), NOW - 20)
        tasks_hook.handle(event('SubagentStop'), NOW)
        self.assertEqual(self.ids(), ['b1'])
        self.assertEqual(self.recent()[0]['attention'], 'needs_you')
        self.assertFalse(self.marker().exists())

    def test_reasons_are_short_and_names_are_cleaned(self):
        tasks_hook.handle(event('PermissionRequest', agent='../../x y', tool_name='mcp__srv__tool; rm -rf /' * 5), NOW)
        files = os.listdir(self.state / tasks_hook.NEEDS_DIR)
        self.assertEqual(files, ['....xy.json'])
        why = self.saved()['sessions']['s-main-0001']['tasks'][0]['attention_reason']
        self.assertLessEqual(len(why), tasks_hook.REASON_MAX)
        self.assertNotIn(' ', why.split(': ', 1)[1])

    def test_stale_markers_are_removed_at_a_stop(self):
        tasks_hook.handle(event('PermissionDenied', agent='gone', tool_name='Bash'), NOW)
        old = NOW - tasks_hook.STALE_AFTER - 10
        os.utime(self.marker('gone'), (old, old))
        tasks_hook.handle(event('PermissionDenied', agent='a1', tool_name='Bash'), NOW)
        tasks_hook.handle(stop_input(), NOW)
        self.assertFalse(self.marker('gone').exists())
        self.assertTrue(self.marker('a1').exists())
        self.assertEqual(self.task()['attention'], 'needs_you')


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
