# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_usage.py."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    'claude_usage', Path(__file__).resolve().parents[1] / 'claude_usage.py')

RESET = 1798518000  # 2026-12-28 23:20 New York


def load_module(state_home):
    os.environ['XDG_STATE_HOME'] = state_home
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


def payload(pct=42.4, reset=RESET, seven=12.0):
    return {'rate_limits': {'five_hour': {'used_percentage': pct, 'resets_at': reset},
                            'seven_day': {'used_percentage': seven, 'resets_at': reset + 86400}}}


class UsageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_saves_and_formats(self):
        record = self.mod.save(payload(), 1798500000)
        self.assertEqual(self.mod.load(), record)
        line = self.mod.status_line(record, 90)
        self.assertEqual(line, '5h 42% (resets 23:20) · 7d 12% (resets 2026-12-29 23:20) · stop at 90%')

    def test_no_rate_limits_keeps_last_record(self):
        self.mod.save(payload(), 1798500000)
        self.assertIsNone(self.mod.save({'model': {}}, 1798500100))
        self.assertEqual(self.mod.load()['five_hour_used_percentage'], 42.4)

    def test_no_record(self):
        self.assertIn('not yet reported', self.mod.status_line(None, 90))
        self.assertIn('no figures saved yet', self.mod.prompt_context(None, 90, 0))

    def test_threshold_default_and_file(self):
        self.assertEqual(self.mod.threshold(), 90)
        self.mod.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.mod.THRESHOLD_FILE.write_text('70\n', encoding='utf-8')
        self.assertEqual(self.mod.threshold(), 70)
        self.mod.THRESHOLD_FILE.write_text('abc', encoding='utf-8')
        self.assertEqual(self.mod.threshold(), 90)
        self.mod.THRESHOLD_FILE.write_text('150', encoding='utf-8')
        self.assertEqual(self.mod.threshold(), 90)

    def test_prompt_below_and_at_threshold(self):
        below = self.mod.save(payload(pct=50), 1798500000)
        text = self.mod.prompt_context(below, 90, 1798500120)
        self.assertIn('five-hour 50%', text)
        self.assertIn('resets 2026-12-28 23:20 New York', text)
        self.assertIn('saved 2 min ago', text)
        self.assertNotIn('STOP DUE', text)
        at = self.mod.save(payload(pct=90), 1798500000)
        self.assertIn('STOP DUE (five-hour)', self.mod.prompt_context(at, 90, 1798500000))

    def test_prompt_and_status_line_without_override_show_the_projection(self):
        record = self.mod.save(payload(pct=50), 1798500000)
        self.assertIn('stop projected at 98%', self.mod.prompt_context(record, None, 1798500000))
        # Without now, no burn rate can be read: the status line shows the 90% fallback.
        self.assertTrue(self.mod.status_line(record, None).endswith('stop at 90% (no history)'))
        # No burn rate over the last 15 minutes (both samples at one time), so the 90% fallback applies.
        at = self.mod.save(payload(pct=91), 1798500000)
        self.assertIn('STOP DUE (five-hour)', self.mod.prompt_context(at, None, 1798500000))

    def test_weekly_only_plan(self):
        weekly = {'rate_limits': {'seven_day': {'used_percentage': 91, 'resets_at': RESET + 86400}}}
        record = self.mod.save(weekly, 1798500000)
        self.assertIsNone(record['five_hour_used_percentage'])
        text = self.mod.prompt_context(record, 90, 1798500000)
        self.assertIn('five-hour not reported', text)
        self.assertIn('STOP DUE (seven-day)', text)
        self.assertIn('one minute after 2026-12-29 23:20 New York', text)
        self.assertEqual(self.mod.status_line(record, 90), '7d 91% (resets 2026-12-29 23:20) · stop at 90%')

    def test_weekly_below_five_hour_absent(self):
        record = self.mod.save({'rate_limits': {'seven_day': {'used_percentage': 40, 'resets_at': RESET}}}, 0)
        self.assertNotIn('STOP DUE', self.mod.prompt_context(record, 90, 0))

    def test_pace_windows(self):
        # An hour before the five-hour reset: 80% elapsed, target 76%; the seven-day window
        # resets a day later, 90000 s of 604800 left: 85.1% elapsed, target 80.9%.
        record = self.mod.save(payload(), 1798500000)
        paces = {p[0]: p[1:] for p in self.mod.pace_windows(record, RESET - 3600)}
        self.assertAlmostEqual(paces['five-hour'][1], 80.0)
        self.assertAlmostEqual(paces['five-hour'][2], 76.0)
        self.assertAlmostEqual(paces['seven-day'][2], (1 - 90000 / 604800) * 95)

    def test_pace_windows_leave_out_passed_or_missing(self):
        record = self.mod.save({'rate_limits': {'five_hour': {'used_percentage': 10, 'resets_at': RESET}}}, 0)
        self.assertEqual(self.mod.pace_windows(record, RESET), [])
        self.assertEqual(self.mod.pace_windows(None, RESET), [])

    def test_pace_arrow(self):
        self.assertEqual(self.mod.pace_arrow(40, 50), '▼')
        self.assertEqual(self.mod.pace_arrow(45, 50), '=')
        self.assertEqual(self.mod.pace_arrow(55, 50), '=')
        self.assertEqual(self.mod.pace_arrow(56, 50), '▲')

    def test_pace_segment_in_status_line(self):
        record = self.mod.save(payload(), 1798500000)
        self.assertEqual(self.mod.pace_segment(record, RESET - 3600), 'Pace 5h U42%/T80% ▼ · 7d U12%/T85% ▼')
        line = self.mod.status_line(record, 90, RESET - 3600)
        self.assertEqual(line, '5h 42% (resets 23:20) · 7d 12% (resets 2026-12-29 23:20) · '
                               'Pace 5h U42%/T80% ▼ · 7d U12%/T85% ▼ · stop at 90%')

    def test_pace_segment_t_is_elapsed_and_arrow_uses_target(self):
        # T shows the elapsed share (80%); the arrow compares usage with 95% of it (76%).
        record = self.mod.save(payload(pct=75.0, seven=90.0), 1798500000)
        self.assertEqual(self.mod.pace_segment(record, RESET - 3600), 'Pace 5h U75%/T80% = · 7d U90%/T85% ▲')

    def test_pace_segment_empty_without_windows(self):
        record = self.mod.save(payload(), 1798500000)
        self.assertEqual(self.mod.pace_segment(record, RESET + 86400), '')
        self.assertNotIn('Pace', self.mod.status_line(record, 90, RESET + 86400))

    def test_bad_values_ignored(self):
        self.assertIsNone(self.mod.save({'rate_limits': {'five_hour': {'used_percentage': 'x'}}}, 0))
        self.assertEqual(self.mod.window('nope', 'five_hour'), (None, None))


class ProjectedStopTest(unittest.TestCase):
    """The projected stop (AGENTS.md, "Work resumes by itself after a usage limit"; decision log,
    2026-12-29): stop when the used share plus ten minutes at the last fifteen minutes' burn rate
    would reach 98% before the reset; 90% with no burn-rate history; the override wins."""

    NOW = 1798500000

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def record(self, five, minutes_left, seven=10.0):
        return {'five_hour_used_percentage': five, 'five_hour_resets_at': self.NOW + minutes_left * 60,
                'seven_day_used_percentage': seven, 'seven_day_resets_at': self.NOW + 3 * 86400,
                'saved_at': self.NOW - 30}

    def history(self, five_now, rate=0.5, seven=10.0):
        """Samples every minute over the last 15 minutes, five-hour usage rising at rate per minute."""
        return [{'t': self.NOW - m * 60, 'five_hour': five_now - rate * m, 'seven_day': seven}
                for m in range(15, -1, -1)]

    def stops(self, record, history, override=None):
        return [item[0] for item in self.mod.should_stop(record, history, self.NOW, override)]

    def test_burn_rate_over_the_last_fifteen_minutes(self):
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, self.history(90.0)), 0.5)
        self.assertAlmostEqual(self.mod.burn_rate('seven_day', self.NOW, self.history(90.0)), 0.0)

    def test_burn_rate_ignores_samples_older_than_fifteen_minutes(self):
        old = [{'t': self.NOW - 50 * 60, 'five_hour': 0.0, 'seven_day': 0.0}]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, old + self.history(90.0)), 0.5)

    def test_burn_rate_none_without_history(self):
        self.assertIsNone(self.mod.burn_rate('five_hour', self.NOW, []))
        one = [{'t': self.NOW, 'five_hour': 50.0, 'seven_day': 1.0}]
        self.assertIsNone(self.mod.burn_rate('five_hour', self.NOW, one))

    def test_burn_rate_after_a_reset_uses_the_new_window_only(self):
        # 99 -> 1 -> 3.5, with resets_at changed at the fall: only the new window counts.
        old, new = self.NOW - 600, self.NOW + 5 * 3600 - 300
        history = [{'t': self.NOW - 600, 'five_hour': 99.0, 'five_hour_resets_at': old},
                   {'t': self.NOW - 300, 'five_hour': 1.0, 'five_hour_resets_at': new},
                   {'t': self.NOW - 150, 'five_hour': 2.25, 'five_hour_resets_at': new},
                   {'t': self.NOW, 'five_hour': 3.5, 'five_hour_resets_at': new}]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, history), 0.5)

    def test_burn_rate_none_for_two_samples_seconds_apart(self):
        # The false stop of 2026-12-30: a stale 71, then 72 nine seconds later.
        history = [{'t': self.NOW - 9, 'five_hour': 10.0, 'seven_day': 71.0},
                   {'t': self.NOW, 'five_hour': 10.0, 'seven_day': 72.0}]
        self.assertIsNone(self.mod.burn_rate('seven_day', self.NOW, history))
        self.assertEqual(self.stops(self.record(10.0, 30, seven=72.0), history), [])

    def test_burn_rate_ignores_stale_figures_below_the_maximum(self):
        # 72 and 71 alternating every 7 seconds for 15 minutes, resets_at unchanged: no burn.
        reset = self.NOW + 3 * 86400
        history = [{'t': self.NOW - s, 'five_hour': 10.0, 'seven_day': 72.0 if (s // 7) % 2 == 0 else 71.0,
                    'seven_day_resets_at': reset} for s in range(0, 15 * 60 + 1, 7)]
        self.assertAlmostEqual(self.mod.burn_rate('seven_day', self.NOW, history), 0.0, places=2)
        self.assertEqual(self.stops(self.record(10.0, 30, seven=72.0), history), [])

    def test_fast_burn_with_resets_at_still_stops(self):
        # 85% now, rising 5 points a minute over the last 6 minutes: 85 + 10 x 5 = 135.
        reset = self.NOW + 30 * 60
        history = [{'t': self.NOW - m * 60, 'five_hour': 85.0 - 5 * m, 'five_hour_resets_at': reset,
                    'seven_day': 10.0, 'seven_day_resets_at': self.NOW + 3 * 86400} for m in range(6, -1, -1)]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, history), 5.0)
        self.assertEqual(self.stops(self.record(85.0, 30), history), ['five-hour'])

    def test_burn_rate_mixes_old_samples_without_resets_at(self):
        # Samples saved before resets_at was kept, then new ones: a fall at the change is stale,
        # not a reset, and the rate runs over both.
        reset = self.NOW + 30 * 60
        history = [{'t': self.NOW - 600, 'five_hour': 40.0},
                   {'t': self.NOW - 480, 'five_hour': 41.0},
                   {'t': self.NOW - 420, 'five_hour': 39.0, 'five_hour_resets_at': reset},
                   {'t': self.NOW - 300, 'five_hour': 43.0, 'five_hour_resets_at': reset},
                   {'t': self.NOW, 'five_hour': 45.0, 'five_hour_resets_at': reset}]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, history), 0.5)

    def test_small_shift_in_resets_at_is_not_a_reset(self):
        # resets_at moves by 30 seconds (within the tolerance) as a stale figure drops: no reset,
        # so the stale sample is ignored and the history is kept.
        reset = self.NOW + 30 * 60
        history = [{'t': self.NOW - 600, 'five_hour': 50.0, 'five_hour_resets_at': reset},
                   {'t': self.NOW - 300, 'five_hour': 49.0, 'five_hour_resets_at': reset + 30},
                   {'t': self.NOW - 240, 'five_hour': 52.5, 'five_hour_resets_at': reset + 30},
                   {'t': self.NOW, 'five_hour': 55.0, 'five_hour_resets_at': reset + 30}]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, history), 0.5)
        # A move of more than 60 seconds is a reset: only the last three samples remain, which
        # span 300 seconds from 49 to 55.
        shifted = [dict(s, five_hour_resets_at=reset + 61) if s['t'] >= self.NOW - 300 else s for s in history]
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW, shifted), 1.2)

    def test_burn_rate_none_under_five_minutes(self):
        history = [{'t': self.NOW - m * 60, 'five_hour': 50.0 + m, 'seven_day': 1.0} for m in range(4, -1, -1)]
        self.assertIsNone(self.mod.burn_rate('five_hour', self.NOW, history))

    def test_example_90_with_30_minutes_left_does_not_stop(self):
        # 90 + 10 x 0.5 = 95, under 98.
        self.assertEqual(self.stops(self.record(90.0, 30), self.history(90.0)), [])

    def test_example_94_with_20_minutes_left_stops(self):
        # 94 + 10 x 0.5 = 99.
        self.assertEqual(self.stops(self.record(94.0, 20), self.history(94.0)), ['five-hour'])

    def test_example_96_with_4_minutes_left_stops(self):
        # 96 + 4 x 0.5 = 98 by the reset.
        self.assertEqual(self.stops(self.record(96.0, 4), self.history(96.0)), ['five-hour'])

    def test_near_the_reset_the_projection_stops_at_the_reset(self):
        # 95 + 2 x 0.5 = 96 by the reset two minutes away: the limit cannot be reached.
        self.assertEqual(self.stops(self.record(95.0, 2), self.history(95.0)), [])

    def test_no_history_falls_back_to_90(self):
        self.assertEqual(self.stops(self.record(89.0, 30), []), [])
        self.assertEqual(self.stops(self.record(90.0, 30), []), ['five-hour'])

    def test_override_replaces_the_projection(self):
        self.assertEqual(self.stops(self.record(75.0, 30), self.history(75.0), override=70), ['five-hour'])
        self.assertEqual(self.stops(self.record(94.0, 20), self.history(94.0), override=96), [])

    def test_stale_missing_or_passed_never_stop(self):
        self.assertEqual(self.mod.should_stop(None, [], self.NOW, None), [])
        stale = dict(self.record(99.0, 30), saved_at=self.NOW - 6 * 3600 - 1)
        self.assertEqual(self.mod.should_stop(stale, [], self.NOW, None), [])
        self.assertEqual(self.stops(self.record(99.0, -1), []), [])

    def test_result_gives_reset_and_window_start(self):
        name, reset, start, basis = self.mod.should_stop(self.record(94.0, 20), self.history(94.0),
                                                         self.NOW, None)[0]
        self.assertEqual((name, reset, start), ('five-hour', self.NOW + 1200, self.NOW + 1200 - 5 * 3600))
        self.assertIn('98%', basis)

    def test_threshold_override_reads_the_file(self):
        self.assertIsNone(self.mod.threshold_override())
        self.mod.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.mod.THRESHOLD_FILE.write_text('70\n', encoding='utf-8')
        self.assertEqual(self.mod.threshold_override(), 70)
        self.mod.THRESHOLD_FILE.write_text('abc', encoding='utf-8')
        self.assertIsNone(self.mod.threshold_override())

    def test_save_keeps_an_hour_of_samples(self):
        self.mod.save(payload(pct=10.0, seven=1.0), self.NOW - 3700)
        self.mod.save(payload(pct=20.0, seven=2.0), self.NOW - 600)
        self.mod.save(payload(pct=22.5, seven=2.25), self.NOW - 300)
        self.mod.save(payload(pct=25.0, seven=2.5), self.NOW)
        history = self.mod.load_history()
        self.assertEqual([s['t'] for s in history], [self.NOW - 600, self.NOW - 300, self.NOW])
        self.assertEqual(history[-1], {'t': self.NOW, 'five_hour': 25.0, 'five_hour_resets_at': RESET,
                                       'seven_day': 2.5, 'seven_day_resets_at': RESET + 86400})
        self.assertAlmostEqual(self.mod.burn_rate('five_hour', self.NOW), 0.5)

    def test_stop_segment_shows_the_projection(self):
        # 50 + 10 x 1.1 = 61, against the 98% line.
        segment = self.mod.stop_segment(self.record(50.0, 30), self.history(50.0, rate=1.1), self.NOW, None)
        self.assertEqual(segment, 'stop: proj 61%/98%')

    def test_stop_segment_takes_the_highest_window(self):
        history = [{'t': self.NOW - m * 60, 'five_hour': 20.0, 'seven_day': 70.0 - 0.2 * m}
                   for m in range(15, -1, -1)]
        segment = self.mod.stop_segment(self.record(20.0, 30, seven=70.0), history, self.NOW, None)
        self.assertEqual(segment, 'stop: proj 72%/98%')

    def test_stop_segment_projects_only_to_the_reset(self):
        # 95 + 2 x 0.5 = 96 by the reset two minutes away.
        segment = self.mod.stop_segment(self.record(95.0, 2), self.history(95.0), self.NOW, None)
        self.assertEqual(segment, 'stop: proj 96%/98%')

    def test_stop_segment_without_history_and_with_override(self):
        self.assertEqual(self.mod.stop_segment(self.record(50.0, 30), [], self.NOW, None),
                         'stop at 90% (no history)')
        self.assertEqual(self.mod.stop_segment(None, [], self.NOW, None), 'stop at 90% (no history)')
        self.assertEqual(self.mod.stop_segment(self.record(50.0, 30), self.history(50.0), self.NOW, 70),
                         'stop at 70%')

    def test_status_line_ends_with_the_stop_segment(self):
        line = self.mod.status_line(self.record(50.0, 30), None, self.NOW, self.history(50.0, rate=1.1))
        self.assertTrue(line.endswith(' · stop: proj 61%/98%'), line)
        self.assertTrue(self.mod.status_line(None, None).endswith('stop at 90% (no history)'))
        self.assertTrue(self.mod.status_line(None, 70).endswith('stop at 70%'))

    def test_pace_aims_at_95(self):
        self.assertEqual(self.mod.PACE_AIM, 0.95)


if __name__ == '__main__':
    unittest.main()
