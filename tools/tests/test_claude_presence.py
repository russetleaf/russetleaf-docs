# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_presence.py: the schedule, the commands and idle detection."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_presence as presence  # noqa: E402

NEW_YORK = ZoneInfo('America/New_York')
NOW = 1798500000  # 2026-12-28 18:20 New York, a Monday, inside the default hours
LATE = NOW + 5 * 3600  # 23:20, outside them
TUESDAY_8 = int(datetime(2026, 12, 29, 8, 0, tzinfo=NEW_YORK).timestamp())


def never_idle():
    raise AssertionError('gdbus must not be called')


def transcript(entries):
    f = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False, encoding='utf-8')
    f.write('\n'.join(json.dumps(e) for e in entries) + '\n')
    f.close()
    return f.name


def stamp(seconds):
    return datetime.fromtimestamp(seconds, ZoneInfo('UTC')).strftime('%Y-%m-%dT%H:%M:%S.000Z')


def operator(seconds, text='go on'):
    return {'type': 'user', 'timestamp': stamp(seconds), 'origin': {'kind': 'human'},
            'message': {'role': 'user', 'content': text}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved_env = os.environ.get('XDG_STATE_HOME')
        os.environ['XDG_STATE_HOME'] = self.tmp.name

    def tearDown(self):
        if self.saved_env is None:
            os.environ.pop('XDG_STATE_HOME', None)
        else:
            os.environ['XDG_STATE_HOME'] = self.saved_env
        self.tmp.cleanup()


class ScheduleTest(Base):
    def test_default_is_8_to_23_every_day(self):
        schedule = presence.load_schedule()
        self.assertEqual(schedule, {'weekdays': (480, 1380), 'weekends': (480, 1380)})
        self.assertTrue(presence.in_hours(schedule, NOW))
        self.assertFalse(presence.in_hours(schedule, LATE))
        self.assertEqual(presence.next_start(schedule, LATE), TUESDAY_8)

    def test_ensure_schedule_writes_the_default_with_its_comment(self):
        presence.ensure_schedule()
        text = presence.schedule_path().read_text(encoding='utf-8')
        self.assertIn('set your own hours', text)
        self.assertEqual(presence.load_schedule(), presence.default_schedule())
        presence.schedule_path().write_text('[hours]\nweekdays = "09:00-17:00"\nweekends = ""\n', encoding='utf-8')
        presence.ensure_schedule()  # an existing file is kept
        self.assertEqual(presence.load_schedule(), {'weekdays': (540, 1020), 'weekends': None})

    def test_bad_file_or_value_means_the_default(self):
        presence.schedule_path().parent.mkdir(parents=True, exist_ok=True)
        for text in ('not toml [', '[hours]\nweekdays = "25:00-26:00"\n', '[hours]\nweekdays = "17:00-09:00"\n'):
            presence.schedule_path().write_text(text, encoding='utf-8')
            self.assertEqual(presence.load_schedule(), presence.default_schedule(), text)

    def test_weekend_hours_and_all_day(self):
        schedule = {'weekdays': (0, 1440), 'weekends': None}
        self.assertTrue(presence.in_hours(schedule, LATE))
        saturday_noon = datetime(2027, 1, 2, 12, 0, tzinfo=NEW_YORK).timestamp()
        self.assertFalse(presence.in_hours(schedule, saturday_noon))
        self.assertEqual(presence.next_start(schedule, saturday_noon),
                         datetime(2027, 1, 4, 0, 0, tzinfo=NEW_YORK).timestamp())
        self.assertIsNone(presence.next_start({'weekdays': None, 'weekends': None}, NOW))


class CommandTest(Base):
    def test_away(self):
        self.assertEqual(presence.command(['away'], NOW), (0, 'Away until "back".'))
        state = presence.presence(NOW, idle_seconds=never_idle)
        self.assertEqual((state['mode'], state['return_at']), ('away', None))

    def test_away_until_a_time(self):
        code, message = presence.command(['away', '20:30'], NOW)
        back = int(datetime(2026, 12, 28, 20, 30, tzinfo=NEW_YORK).timestamp())
        self.assertEqual((code, message), (0, 'Away until 2026-12-28 20:30 New York.'))
        state = presence.presence(NOW, idle_seconds=never_idle)
        self.assertEqual((state['mode'], state['return_at']), ('away', back))
        # After the time, the override has expired and the schedule applies.
        self.assertEqual(presence.presence(back + 60, idle_seconds=never_idle)['mode'], 'present')

    def test_away_until_an_earlier_clock_means_tomorrow(self):
        presence.command(['away', '07:15'], NOW)
        self.assertEqual(presence.read_override(NOW)['until'],
                         int(datetime(2026, 12, 29, 7, 15, tzinfo=NEW_YORK).timestamp()))

    def test_bad_time_refused(self):
        self.assertEqual(presence.command(['away', '25:00'], NOW)[0], 2)
        self.assertFalse(presence.override_path().exists())
        self.assertEqual(presence.command(['later'], NOW)[0], 2)

    def test_back_overrides_the_schedule_until_it_next_changes(self):
        self.assertEqual(presence.presence(LATE, idle_seconds=never_idle)['mode'], 'away')
        code, message = presence.command(['back'], LATE)
        self.assertEqual((code, message), (0, 'Back; present until 2026-12-29 08:00 New York.'))
        self.assertEqual(presence.presence(LATE, idle_seconds=never_idle)['mode'], 'present')

    def test_back_clears_an_away(self):
        presence.command(['away'], NOW)
        presence.command(['back'], NOW + 60)
        self.assertEqual(presence.presence(NOW + 120, idle_seconds=never_idle)['mode'], 'present')

    def test_broken_override_is_ignored(self):
        presence.override_path().parent.mkdir(parents=True, exist_ok=True)
        presence.override_path().write_text('{"mode": "elsewhere"}', encoding='utf-8')
        self.assertIsNone(presence.read_override(NOW))
        presence.override_path().write_text('not json', encoding='utf-8')
        self.assertEqual(presence.presence(NOW, idle_seconds=never_idle)['mode'], 'present')


class IdleTest(Base):
    def test_outside_hours_is_away_with_the_next_start(self):
        state = presence.presence(LATE, idle_seconds=never_idle)
        self.assertEqual((state['mode'], state['return_at']), ('away', TUESDAY_8))

    def test_idle_in_hours_needs_both_readings(self):
        old = transcript([operator(NOW - 40 * 60)])
        self.assertEqual(presence.presence(NOW, old, idle_seconds=lambda: 31 * 60)['mode'], 'idle')
        self.assertEqual(presence.presence(NOW, old, idle_seconds=lambda: 10 * 60)['mode'], 'present')

    def test_recent_message_is_present_without_gdbus(self):
        recent = transcript([operator(NOW - 40 * 60), operator(NOW - 5 * 60)])
        self.assertEqual(presence.presence(NOW, recent, idle_seconds=never_idle)['mode'], 'present')

    def test_agent_messages_are_not_the_operators(self):
        lines = [operator(NOW - 40 * 60),
                 {'type': 'user', 'timestamp': stamp(NOW - 60), 'origin': {'kind': 'task-notification'},
                  'message': {'role': 'user', 'content': '<task-notification>x</task-notification>'}},
                 {'type': 'user', 'timestamp': stamp(NOW - 60), 'isMeta': True,
                  'message': {'role': 'user', 'content': 'reminder'}},
                 {'type': 'user', 'timestamp': stamp(NOW - 60),
                  'message': {'role': 'user', 'content': [{'type': 'tool_result', 'content': 'ok'}]}}]
        self.assertEqual(presence.last_operator_message(transcript(lines)), NOW - 40 * 60)

    def test_failures_fail_toward_present(self):
        old = transcript([operator(NOW - 40 * 60)])
        self.assertEqual(presence.presence(NOW, old, idle_seconds=lambda: None)['mode'], 'present')
        self.assertEqual(presence.presence(NOW, '/nonexistent/transcript.jsonl',
                                           idle_seconds=never_idle)['mode'], 'present')
        self.assertEqual(presence.presence(NOW, None, idle_seconds=never_idle)['mode'], 'present')
        no_stamp = transcript([{'type': 'user', 'message': {'role': 'user', 'content': 'hi'}}])
        self.assertEqual(presence.presence(NOW, no_stamp, idle_seconds=never_idle)['mode'], 'present')

    def test_mutter_reply_parsed_and_failures_none(self):
        def run(reply, code=0):
            return lambda *a, **k: subprocess.CompletedProcess(a, code, stdout=reply, stderr='')
        self.assertEqual(presence.mutter_idle_seconds(run('(uint64 29825,)\n')), 29.825)
        self.assertIsNone(presence.mutter_idle_seconds(run('(uint64 29825,)', code=1)))
        self.assertIsNone(presence.mutter_idle_seconds(run('Error: no such interface')))

        def missing(*_a, **_k):
            raise FileNotFoundError('gdbus')

        def slow(*_a, **_k):
            raise subprocess.TimeoutExpired('gdbus', 3)
        self.assertIsNone(presence.mutter_idle_seconds(missing))
        self.assertIsNone(presence.mutter_idle_seconds(slow))

    def test_mutter_is_asked_never_logind(self):
        self.assertIn('org.gnome.Mutter.IdleMonitor.GetIdletime', presence.GDBUS)
        self.assertNotIn('login1', ' '.join(presence.GDBUS))


if __name__ == '__main__':
    unittest.main()
