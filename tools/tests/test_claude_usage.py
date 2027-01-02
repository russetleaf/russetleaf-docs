# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_usage.py: saving the figures, the even-flow pacing and the stops."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    'claude_usage', Path(__file__).resolve().parents[1] / 'claude_usage.py')

NOW = 1798500000  # 2026-12-28 18:20 New York, a Monday
RESET = NOW + 5 * 3600  # 2026-12-28 23:20 New York
HOUR = 3600
# Run from rl-console's pane 1, the tests would inherit its variables; each test sets its own.
os.environ.pop('RL_CONSOLE', None)
os.environ.pop('RL_CONSOLE_TEST', None)


def load_module(state_home):
    os.environ['XDG_STATE_HOME'] = state_home
    module = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(module)
    return module


def payload(pct=42.4, reset=RESET, seven=12.0):
    return {'rate_limits': {'five_hour': {'used_percentage': pct, 'resets_at': reset},
                            'seven_day': {'used_percentage': seven, 'resets_at': reset + 86400}}}


def record(five=5.0, five_left=3 * HOUR, week=50.0, week_left=84 * HOUR, saved=NOW - 30):
    """A saved record; by default the week is on its line (50% used, half the week left)."""
    return {'five_hour_used_percentage': five,
            'five_hour_resets_at': None if five_left is None else NOW + five_left,
            'seven_day_used_percentage': week,
            'seven_day_resets_at': None if week_left is None else NOW + week_left, 'saved_at': saved}


def rate_history(rise5_each, rise7_each, week_reset, start7=6.0):
    """Two stretches of samples more than five hours ago (so they leave the integral alone),
    the five-hour window reset between them; in each, the five-hour meter rises rise5_each and
    the weekly meter rise7_each."""
    samples, week = [], start7
    for n, base in enumerate((NOW - 20 * HOUR, NOW - 12 * HOUR)):
        five_reset = base + 5 * HOUR
        for step in range(5):
            samples.append({'t': base + step * HOUR, 'five_hour': rise5_each * step / 4,
                            'five_hour_resets_at': five_reset, 'seven_day': week + rise7_each * step / 4,
                            'seven_day_resets_at': week_reset})
        week += rise7_each
    return samples


class UsageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_saves_and_formats(self):
        saved = self.mod.save(payload(), NOW)
        self.assertEqual(self.mod.load(), saved)
        line = self.mod.status_line(saved, 90)
        self.assertEqual(line, '5h 42% (resets 23:20) · 7d 12% (resets 2026-12-29 23:20) · stop at 90%')

    def test_no_rate_limits_keeps_last_record(self):
        self.mod.save(payload(), NOW)
        self.assertIsNone(self.mod.save({'model': {}}, NOW + 100))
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
        below = self.mod.save(payload(pct=50), NOW)
        text = self.mod.prompt_context(below, 90, NOW + 120)
        self.assertIn('five-hour 50%', text)
        self.assertIn('resets 2026-12-28 23:20 New York', text)
        self.assertIn('saved 2 min ago', text)
        self.assertNotIn('STOP DUE', text)
        at = self.mod.save(payload(pct=90), NOW)
        self.assertIn('STOP DUE (five-hour)', self.mod.prompt_context(at, 90, NOW))

    def test_prompt_without_override_states_the_plan_and_the_stops(self):
        saved = self.mod.save(payload(pct=50), NOW)
        text = self.mod.prompt_context(saved, None, NOW)
        self.assertIn('stops on readings only: five-hour at 90%, seven-day at 99.5%', text)
        self.assertIn('pacing: seven-day 12% used against a target line of', text)
        self.assertIn('agents: floor', text)
        self.assertTrue(self.mod.status_line(saved, None).endswith('stop 5h 90% · 7d 99.5%'))
        at = self.mod.save(payload(pct=91), NOW)
        self.assertIn('STOP DUE (five-hour): 91% used, at or above the 90% stop', self.mod.prompt_context(at, None, NOW))

    def test_weekly_only_plan(self):
        weekly = {'rate_limits': {'seven_day': {'used_percentage': 91, 'resets_at': RESET + 86400}}}
        saved = self.mod.save(weekly, NOW)
        self.assertIsNone(saved['five_hour_used_percentage'])
        text = self.mod.prompt_context(saved, 90, NOW)
        self.assertIn('five-hour not reported', text)
        self.assertIn('STOP DUE (seven-day)', text)
        self.assertIn('2026-12-29 23:21 New York, one minute after 2026-12-29 23:20', text)
        self.assertEqual(self.mod.status_line(saved, 90), '7d 91% (resets 2026-12-29 23:20) · stop at 90%')
        # Without the override, 91% of the week is under the 99.5% stop.
        self.assertNotIn('STOP DUE', self.mod.prompt_context(saved, None, NOW))

    def test_weekly_below_five_hour_absent(self):
        saved = self.mod.save({'rate_limits': {'seven_day': {'used_percentage': 40, 'resets_at': RESET}}}, 0)
        self.assertNotIn('STOP DUE', self.mod.prompt_context(saved, 90, 0))

    def test_bad_values_ignored(self):
        self.assertIsNone(self.mod.save({'rate_limits': {'five_hour': {'used_percentage': 'x'}}}, 0))
        self.assertEqual(self.mod.window('nope', 'five_hour'), (None, None))

    def test_save_keeps_a_day_of_samples_at_most_one_a_minute(self):
        self.mod.save(payload(pct=10.0, seven=1.0), NOW - 25 * HOUR)
        self.mod.save(payload(pct=20.0, seven=2.0), NOW - 600)
        self.mod.save(payload(pct=21.0, seven=2.0), NOW - 590)  # ten seconds later: not kept
        self.mod.save(payload(pct=25.0, seven=2.5), NOW)
        history = self.mod.load_history()
        self.assertEqual([s['t'] for s in history], [NOW - 600, NOW])
        self.assertEqual(history[-1], {'t': NOW, 'five_hour': 25.0, 'five_hour_resets_at': RESET,
                                       'seven_day': 2.5, 'seven_day_resets_at': RESET + 86400})
        self.assertEqual(self.mod.load()['five_hour_used_percentage'], 25.0)

    def test_status_line_with_now_shows_the_pace_and_the_stops(self):
        line = self.mod.status_line(record(), None, NOW, history=[])
        self.assertIn('Pace 7d U50%/L50% = · budget 3.0%/window · rate 0.25 default · 5h C75% · '
                      'agents 4-8 · present', line)
        self.assertTrue(line.endswith(' · stop 5h 90% · 7d 99.5%'), line)

    def test_status_line_without_a_weekly_reset_has_no_pace(self):
        line = self.mod.status_line(record(week_left=-1), None, NOW, history=[])
        self.assertNotIn('Pace', line)

    def test_pace_arrow(self):
        self.assertEqual(self.mod.pace_arrow(40, 50, 3), '▼')
        self.assertEqual(self.mod.pace_arrow(48, 50, 3), '=')
        self.assertEqual(self.mod.pace_arrow(53, 50, 3), '=')
        self.assertEqual(self.mod.pace_arrow(54, 50, 3), '▲')


class ExchangeRateTest(unittest.TestCase):
    """Weekly points per five-hour point, from the saved samples."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_until_enough_samples(self):
        self.assertEqual(self.mod.exchange_rate([]), (0.25, 'default'))
        # Two stretches of 10 five-hour points each: 20, under the 30 needed.
        self.assertEqual(self.mod.exchange_rate(rate_history(10, 1, NOW + 48 * HOUR)), (0.25, 'default'))

    def test_measured_across_a_five_hour_reset(self):
        rate, source = self.mod.exchange_rate(rate_history(20, 2, NOW + 48 * HOUR))
        self.assertEqual(source, 'measured')
        self.assertAlmostEqual(rate, 0.1)

    def test_stale_readings_below_the_highest_are_ignored(self):
        history = rate_history(20, 2, NOW + 48 * HOUR)
        stale = dict(history[3], t=history[3]['t'] + 60, five_hour=0.0, seven_day=0.0)
        rate, _ = self.mod.exchange_rate(history + [stale])
        self.assertAlmostEqual(rate, 0.1)

    def test_samples_without_resets_at_split_on_a_large_fall(self):
        history = [{'t': NOW - 10 * HOUR + m * 600, 'five_hour': 2.0 * m, 'seven_day': 10 + 0.1 * m}
                   for m in range(11)]
        history += [{'t': NOW - 5 * HOUR + m * 600, 'five_hour': 2.0 * m, 'seven_day': 11 + 0.1 * m}
                    for m in range(11)]
        rate, source = self.mod.exchange_rate(history)
        self.assertEqual(source, 'measured')
        self.assertAlmostEqual(rate, 0.05)

    def test_rate_held_within_bounds(self):
        rate, _ = self.mod.exchange_rate(rate_history(20, 60, NOW + 48 * HOUR, start7=0.0))
        self.assertEqual(rate, 1.0)


class PlanTest(unittest.TestCase):
    """The budget, the target line, the ceiling and the agents (brief 293, option A)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, rec=None, history=None, presence=None):
        return self.mod.pace_plan(rec or record(), history or [], NOW, presence)

    def test_full_week_budget(self):
        # 100 / 7 = 14.29% a day; / 4.8 windows = 2.98% a window.
        self.assertAlmostEqual(self.mod.budget(0.0, NOW + 7 * 86400, NOW), 100 / 33.6)

    def test_example_10_percent_with_2_days_left_raises_the_ceiling(self):
        # 90 / 9.6 = 9.375 weekly points a window; at a measured 0.1 that needs 93.75% of a
        # five-hour window, over the 75% ceiling, so the week is catching up: 61 points behind
        # the line (71.4%) raises the ceiling to its 95% limit and the stop to 97%.
        rec = record(five=30.0, five_left=2.5 * HOUR, week=10.0, week_left=48 * HOUR)
        plan = self.plan(rec, rate_history(20, 2, NOW + 48 * HOUR))
        self.assertAlmostEqual(plan['windows_left'], 9.6)
        self.assertAlmostEqual(plan['budget'], 9.375)
        self.assertAlmostEqual(plan['rate'], 0.1)
        self.assertEqual(plan['rate_source'], 'measured')
        self.assertAlmostEqual(plan['five_target'], 93.75)
        self.assertTrue(plan['catching_up'])
        self.assertAlmostEqual(plan['line'], 99.9 * 5 / 7)
        self.assertEqual(plan['ceiling'], 95.0)
        self.assertEqual(plan['five_stop'], 97.0)
        self.assertEqual(plan['agents_floor'], 16)

    def test_same_example_at_the_default_rate_keeps_75(self):
        plan = self.plan(record(five=10.0, five_left=2.5 * HOUR, week=10.0, week_left=48 * HOUR))
        self.assertAlmostEqual(plan['budget'], 9.375)
        self.assertEqual(plan['rate_source'], 'default')
        self.assertFalse(plan['catching_up'])
        self.assertEqual(plan['ceiling'], 75.0)
        self.assertEqual(plan['five_stop'], 90.0)

    def test_ceiling_rises_in_step_with_how_far_behind(self):
        # At 0.04 weekly points per five-hour point every budget below needs over 75%.
        history = rate_history(25, 1, NOW + 84 * HOUR)
        behind_10 = self.plan(record(week=40.0), history)
        behind_5 = self.plan(record(week=45.0), history)
        self.assertTrue(behind_10['catching_up'] and behind_5['catching_up'])
        self.assertAlmostEqual(behind_10['ceiling'], 75 + 9.95)
        self.assertAlmostEqual(behind_5['ceiling'], 75 + 4.95)

    def test_on_the_line_the_floor_is_the_base(self):
        plan = self.plan()
        self.assertEqual((plan['agents_floor'], plan['agents_ceiling']), (4, 8))
        self.assertIsNone(plan['hold'])

    def test_behind_raises_the_floor_in_proportion(self):
        # 4.95 points behind at 3.27 points a window: 1.51 windows; 4 + 4 x 1.51 = 10.05.
        plan = self.plan(record(week=45.0))
        self.assertEqual((plan['agents_floor'], plan['agents_ceiling']), (11, 15))

    def test_ahead_lowers_the_floor_to_zero(self):
        plan = self.plan(record(week=55.0))
        self.assertEqual(plan['agents_floor'], 0)
        self.assertEqual(plan['agents_ceiling'], 4)

    def test_floor_capped_at_16(self):
        self.assertEqual(self.plan(record(week=10.0, week_left=48 * HOUR))['agents_floor'], 16)

    def test_integral_raises_the_floor_after_time_behind(self):
        reset = NOW + 84 * HOUR
        history = [{'t': NOW - m * 600, 'five_hour': 5.0, 'seven_day': 45.0, 'seven_day_resets_at': reset}
                   for m in range(30)]
        self.assertGreater(self.mod.integral(history, NOW, reset), 0.5)
        self.assertGreaterEqual(self.plan(history=history)['agents_floor'], 6)
        # Older than five hours: no effect.
        old = [dict(s, t=s['t'] - 6 * HOUR) for s in history]
        self.assertEqual(self.mod.integral(old, NOW, reset), 0.0)

    def test_integral_is_held_within_its_limit(self):
        reset = NOW + 48 * HOUR
        history = [{'t': NOW - m * 600, 'seven_day': 1.0, 'seven_day_resets_at': reset} for m in range(30)]
        self.assertEqual(self.mod.integral(history, NOW, reset), 2.0)

    def test_five_hour_window_at_its_ceiling_holds(self):
        plan = self.plan(record(five=75.0, week=40.0))
        self.assertEqual((plan['agents_floor'], plan['agents_ceiling']), (0, 0))
        self.assertIn('ceiling', plan['hold'])

    def test_five_hour_window_ahead_of_its_line_holds(self):
        # 40% elapsed of a window whose target is 11.9%: its line is 4.8%, so 20% is ahead.
        plan = self.plan(record(five=20.0))
        self.assertEqual(plan['agents_floor'], 0)
        self.assertIn('ahead of its line', plan['hold'])

    def test_week_behind_its_line_ignores_the_five_hour_line(self):
        # The live case of the review of #996: five-hour 30% (its line 11%), seven-day 72% with
        # 30 hours left (its line 82%, 10 points behind). Only the ceiling and the stops limit
        # the agents, so the step's floor applies: 4 + 4 x 2.16 = 12.6, a floor of 13.
        plan = self.plan(record(five=30.0, five_left=2 * HOUR, week=72.0, week_left=30 * HOUR))
        self.assertGreater(plan['gap'], 9.9)
        self.assertIsNone(plan['hold'])
        self.assertEqual(plan['agents_floor'], 13)
        # At the 75% ceiling the hold still applies.
        held = self.plan(record(five=75.0, five_left=2 * HOUR, week=72.0, week_left=30 * HOUR))
        self.assertEqual(held['agents_floor'], 0)

    def test_fresh_window_first_minutes(self):
        # Two minutes into a new window, 1% used: no hold, no stop, the floor applies.
        rec = record(five=1.0, five_left=5 * HOUR - 120)
        plan = self.plan(rec)
        self.assertIsNone(plan['hold'])
        self.assertEqual(plan['agents_floor'], 4)
        self.assertEqual(self.mod.should_stop(rec, [], NOW), [])

    def test_no_plan_without_fresh_weekly_figures(self):
        self.assertIsNone(self.plan(record(week_left=None)))
        self.assertIsNone(self.mod.pace_plan(record(saved=NOW - 6 * HOUR - 1), [], NOW))
        self.assertIsNone(self.mod.pace_plan(None, [], NOW))
        rec = record()
        rec['seven_day_used_percentage'] = None
        self.assertIsNone(self.mod.pace_plan(rec, [], NOW))

    def test_idle_halves_the_reserve(self):
        plan = self.plan(presence={'mode': 'idle', 'return_at': None})
        self.assertEqual(plan['ceiling'], 87.5)
        self.assertEqual(plan['five_stop'], 90.0)

    def test_away_drops_the_reserve(self):
        plan = self.plan(presence={'mode': 'away', 'return_at': None})
        self.assertEqual((plan['mode'], plan['ceiling'], plan['five_stop']), ('away', 97.0, 97.0))

    def test_away_versus_present(self):
        present = self.plan(presence={'mode': 'present', 'return_at': None})
        away = self.plan(presence={'mode': 'away', 'return_at': NOW + 4 * HOUR})  # back after the reset
        self.assertEqual((present['ceiling'], away['ceiling']), (75.0, 97.0))

    def test_window_still_running_at_the_return_keeps_the_present_limits(self):
        plan = self.plan(presence={'mode': 'away', 'return_at': NOW + HOUR})  # the window resets in 3 hours
        self.assertEqual((plan['mode'], plan['ceiling'], plan['five_stop']), ('present', 75.0, 90.0))

    def test_plan_text_names_the_parts(self):
        text = self.mod.plan_text(self.plan(record(week=45.0)))
        self.assertIn('seven-day 45% used against a target line of 50% (5 points behind)', text)
        self.assertIn('exchange rate 0.25 weekly points per five-hour point (default)', text)
        self.assertIn('agents: floor 11, ceiling 15', text)


class HoldLiftsTest(unittest.TestCase):
    """When the pace's hold lifts, the latest time a resume may be scheduled for (the
    operator's order, decision log, 2026-12-30)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def lifts(self, rec, presence=None):
        return self.mod.hold_lifts_at(rec, [], NOW, presence)

    def test_no_hold_gives_none(self):
        self.assertIsNone(self.lifts(record(week=45.0)))  # behind: agents due
        self.assertIsNone(self.lifts(record(week=55.0, five=5.0)))  # ahead: floor 0, no hold
        self.assertIsNone(self.lifts(record(saved=NOW - 7 * HOUR)))  # stale: no plan

    def test_at_the_ceiling_lifts_at_the_five_hour_reset(self):
        rec = record(five=80.0, five_left=20 * 60)
        self.assertEqual(self.mod.pace_plan(rec, [], NOW)['hold_kind'], 'ceiling')
        self.assertEqual(self.lifts(rec), NOW + 20 * 60)

    def test_a_later_reset_is_checked_again_within_30_minutes(self):
        # The ceiling can rise before the reset (catching up, idle), so the hold is checked again.
        self.assertEqual(self.lifts(record(five=80.0)), NOW + 30 * 60)
        self.assertEqual(self.lifts(record(five=15.0, five_left=HOUR, week=52.0)), NOW + HOUR - 2250)

    def state(self, name):
        path = Path(self.tmp.name) / 'russetleaf' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def test_end_of_working_hours_comes_first(self):
        # NOW is 18:20 New York on a Monday; working hours end at 18:30, when away raises the
        # ceiling to 97%.
        self.state('presence.toml').write_text('[hours]\nweekdays = "08:00-18:30"\nweekends = ""\n',
                                               encoding='utf-8')
        self.assertEqual(self.lifts(record(five=80.0)), NOW + 600)

    def test_the_override_until_comes_first(self):
        self.state('presence-override').write_text(
            json.dumps({'mode': 'back', 'until': NOW + 900, 'set_at': NOW}), encoding='utf-8')
        self.assertEqual(self.lifts(record(five=80.0)), NOW + 900)
        self.assertEqual(self.mod.presence_changes_at(NOW), NOW + 900)

    def test_ahead_of_the_line_lifts_when_the_line_comes_within_the_slack(self):
        # The week 2 points ahead (52% at a 49.95% line), so the week's own line passes it only
        # after the five-hour reset. Five-hour target 48 / 16.8 / 0.25 = 11.43%; 15% used is
        # within 5 points of the line once the elapsed share reaches 10 / 11.43 = 0.875, that
        # is 0.125 x 5 hours = 2250 s before the reset an hour from now.
        rec = record(five=15.0, five_left=HOUR, week=52.0)
        self.assertEqual(self.mod.pace_plan(rec, [], NOW)['hold_kind'], 'line')
        self.assertEqual(self.lifts(rec), NOW + HOUR - 2250)

    def test_ahead_of_the_line_capped_at_the_reset(self):
        rec = record(five=40.0, five_left=20 * 60, week=52.0)  # 35 points over a 11.43% target
        self.assertEqual(self.mod.pace_plan(rec, [], NOW)['hold_kind'], 'line')
        self.assertEqual(self.lifts(rec), NOW + 20 * 60)

    def test_week_falling_behind_its_line_lifts_the_line_hold_first(self):
        # The week at 50% against a 49.95% line: the line passes 50% in 302 seconds, when the
        # week is behind and only the ceiling limits the agents.
        rec = record(five=20.0, five_left=HOUR, week=50.0)
        self.assertEqual(self.mod.pace_plan(rec, [], NOW)['hold_kind'], 'line')
        lifts = self.lifts(rec)
        self.assertEqual(lifts, int(NOW + 84 * HOUR - 7 * 86400 * (1 - 50.0 / 99.9)))
        self.assertIsNone(self.mod.pace_plan(rec, [], lifts + 1)['hold'])

    def test_week_used_up_lifts_at_the_seven_day_reset(self):
        rec = record(five=5.0, week=100.0)
        self.assertEqual(self.mod.pace_plan(rec, [], NOW)['hold_kind'], 'week')
        self.assertEqual(self.lifts(rec), NOW + 84 * HOUR)

    def test_no_five_hour_reset_gives_none(self):
        self.assertIsNone(self.lifts(record(five=80.0, five_left=None)))


class StopTest(unittest.TestCase):
    """Stops only on readings (brief 293, option A item 5)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.mod = load_module(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def stops(self, rec, history=None, override=None, presence=None):
        return [item[0] for item in self.mod.should_stop(rec, history or [], NOW, override, presence)]

    def test_five_hour_stops_at_90(self):
        self.assertEqual(self.stops(record(five=89.0)), [])
        self.assertEqual(self.stops(record(five=90.0)), ['five-hour'])

    def test_five_hour_stops_at_97_while_catching_up(self):
        history = rate_history(20, 2, NOW + 48 * HOUR)
        self.assertEqual(self.stops(record(five=95.0, week=10.0, week_left=48 * HOUR), history), [])
        due = self.mod.should_stop(record(five=97.0, week=10.0, week_left=48 * HOUR), history, NOW)
        self.assertEqual(due[0][0], 'five-hour')
        self.assertIn('the 97% stop (catching up)', due[0][3])

    def test_five_hour_stops_at_97_away(self):
        away = {'mode': 'away', 'return_at': None}
        self.assertEqual(self.stops(record(five=96.0), presence=away), [])
        due = self.mod.should_stop(record(five=97.0), [], NOW, None, away)
        self.assertIn('the 97% stop (away)', due[0][3])
        # Without weekly figures, away still moves the stop to 97%.
        self.assertEqual(self.stops(record(five=96.0, week_left=None), presence=away), [])

    def test_seven_day_stops_at_99_5(self):
        self.assertEqual(self.stops(record(five=1.0, week=99.4)), [])
        self.assertEqual(self.stops(record(five=1.0, week=99.5)), ['seven-day'])

    def test_stale_sample_pair_never_stops(self):
        # The false stop of 2026-12-30: a stale 71, then 72 nine seconds later.
        history = [{'t': NOW - 9, 'five_hour': 10.0, 'seven_day': 71.0},
                   {'t': NOW, 'five_hour': 10.0, 'seven_day': 72.0}]
        self.assertEqual(self.stops(record(five=10.0, week=72.0), history), [])

    def test_no_projection_near_the_limit(self):
        # 89% rising a point a minute: the old projection stopped here; readings do not.
        history = [{'t': NOW - m * 60, 'five_hour': 89.0 - m, 'seven_day': 50.0} for m in range(15, -1, -1)]
        self.assertEqual(self.stops(record(five=89.0), history), [])
        self.assertFalse(hasattr(self.mod, 'burn_rate'))

    def test_override_replaces_the_stops(self):
        self.assertEqual(self.stops(record(five=75.0), override=70), ['five-hour'])
        self.assertEqual(self.stops(record(five=94.0), override=96), [])

    def test_stale_missing_or_passed_never_stop(self):
        self.assertEqual(self.mod.should_stop(None, [], NOW), [])
        self.assertEqual(self.stops(record(five=99.0, saved=NOW - 6 * HOUR - 1)), [])
        self.assertEqual(self.stops(record(five=99.0, five_left=-60)), [])

    def test_result_gives_reset_and_window_start(self):
        name, reset, start, basis = self.mod.should_stop(record(five=94.0, five_left=1200), [], NOW)[0]
        self.assertEqual((name, reset, start), ('five-hour', NOW + 1200, NOW + 1200 - 5 * HOUR))
        self.assertIn('90%', basis)

    def test_restart_one_minute_after_the_reset(self):
        due = self.mod.should_stop(record(five=95.0, five_left=HOUR), [], NOW)
        self.assertEqual(self.mod.restart_time(due), NOW + HOUR + 60)
        self.assertEqual(self.mod.restart_time(due, {'mode': 'present', 'return_at': NOW + 2 * HOUR}),
                         NOW + HOUR + 60)
        self.assertIn('one minute after 2026-12-28 19:20', self.mod.restart_text(due))

    def test_known_return_soon_after_the_reset_sets_the_restart(self):
        due = self.mod.should_stop(record(five=97.0, five_left=HOUR), [], NOW, None,
                                   {'mode': 'away', 'return_at': None})
        soon = {'mode': 'away', 'return_at': NOW + 2 * HOUR}
        late = {'mode': 'away', 'return_at': NOW + 4 * HOUR}
        self.assertEqual(self.mod.restart_time(due, soon), NOW + 2 * HOUR)
        self.assertIn('the operator\'s known return', self.mod.restart_text(due, soon))
        self.assertEqual(self.mod.restart_time(due, late), NOW + HOUR + 60)

    def test_threshold_override_reads_the_file(self):
        self.assertIsNone(self.mod.threshold_override())
        self.mod.STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.mod.THRESHOLD_FILE.write_text('70\n', encoding='utf-8')
        self.assertEqual(self.mod.threshold_override(), 70)
        self.mod.THRESHOLD_FILE.write_text('abc', encoding='utf-8')
        self.assertIsNone(self.mod.threshold_override())

    def test_stop_segment(self):
        self.assertEqual(self.mod.stop_segment(None, None), 'stop 5h 90% · 7d 99.5%')
        self.assertEqual(self.mod.stop_segment(None, 70), 'stop at 70%')
        plan = self.mod.pace_plan(record(), [], NOW, {'mode': 'away', 'return_at': None})
        self.assertEqual(self.mod.stop_segment(plan, None), 'stop 5h 97% · 7d 99.5%')

    def test_presence_fails_toward_present(self):
        broken = self.mod.presence_mod.presence
        try:
            def fail(*_args, **_kwargs):
                raise RuntimeError('broken')
            self.mod.presence_mod.presence = fail
            self.assertEqual(self.mod.current_presence(NOW)['mode'], 'present')
        finally:
            self.mod.presence_mod.presence = broken


class ActivityLineTest(unittest.TestCase):
    """The status line's second line (quiet-interface decision 1, B, 2026-12-31)."""

    def setUp(self):
        self.mod = load_module(tempfile.mkdtemp())
        self.mod.STATE_DIR.mkdir(parents=True, exist_ok=True)

    def write(self, name, text):
        (self.mod.STATE_DIR / name).write_text(text, encoding='utf-8')

    def tasks(self, saved=NOW - 60, tasks=None):
        default = [{'id': 'a1', 'type': 'subagent', 'agent_type': 'prep'},
                   {'id': 'a2', 'type': 'subagent', 'agent_type': 'prep'},
                   {'id': 'a3', 'type': 'subagent', 'agent_type': 'reviewer'},
                   {'id': 'b1', 'type': 'shell'}]
        self.write('background-tasks.json', json.dumps(
            {'version': 1, 'sessions': {'s1': {'saved_at': saved, 'tasks': default if tasks is None else tasks}}}))

    def test_the_full_line(self):
        self.tasks()
        self.write('open-items.md', '# Open items\n\nNotes.\n\n## Decisions\n\n**Ranked:**\n\n'
                   '1. **R46 rating** (security): about 3 minutes.\n    - nested, not an item\n'
                   '0a1. Brief 300: answer.\n- Merge #12.\n\n## Hand-offs\n\n1. Not counted.\n')
        self.write('waiting-runs.json', json.dumps({'key': 'k', 'runs': [{'id': 1}], 'warnings': []}))
        self.assertEqual(self.mod.activity_line(NOW),
                         'agents 3 running (2 prep, 1 reviewer) · decisions 3 · approvals waiting 1 · next: R46 rating')

    def test_parts_left_out_when_their_files_are_missing(self):
        self.assertEqual(self.mod.activity_line(NOW), '')
        self.write('open-items.md', '# Open items\n\n## Decisions\n\nNone\n')
        self.assertEqual(self.mod.activity_line(NOW), 'decisions 0')

    def test_old_and_stale_task_lists(self):
        self.tasks(saved=NOW - 25 * 60, tasks=[])
        self.assertEqual(self.mod.tasks_segment(NOW), 'agents 0 running (25 min old)')
        self.tasks(saved=NOW - 7 * HOUR)
        self.assertEqual(self.mod.tasks_segment(NOW), '')
        self.write('background-tasks.json', 'not json')
        self.assertEqual(self.mod.tasks_segment(NOW), '')

    def test_every_agent_task_type_counts(self):
        tasks = [{'id': f'a{n}', 'type': kind, 'agent_type': 'prep'}
                 for n, kind in enumerate(sorted(self.mod.AGENT_TASK_TYPES))]
        self.tasks(tasks=tasks + [{'id': 'b1', 'type': 'shell'}, {'id': 'm1', 'type': 'monitor'}])
        self.assertEqual(self.mod.tasks_segment(NOW), f'agents {len(tasks)} running ({len(tasks)} prep)')
        self.tasks(tasks=[{'id': 'a1', 'type': 'local_agent'}])
        self.assertEqual(self.mod.tasks_segment(NOW), 'agents 1 running (1 agent)')

    def test_item_title_and_key(self):
        self.assertEqual(self.mod.item_title("R46's rating and treatment (the job's actions): 3 min"),
                         "R46's rating and treatment")
        self.assertEqual(len(self.mod.item_title('x' * 100)), 60)
        self.assertEqual(self.mod.item_key('**A**  `b`\tc'), 'A b c')


if __name__ == '__main__':
    unittest.main()


class ConsoleTestPromptTest(unittest.TestCase):
    """The prompt line is left out of the console's test session only when RL_CONSOLE_TEST=1,
    the session ID matches console-session and its second line is test=1 (quiet-interface
    decision 6, B, 2027-01-02)."""

    SESSION = '11111111-2222-3333-4444-555555555555'

    def run_prompt(self, value, file=None, session=SESSION):
        import subprocess
        import sys
        home = tempfile.mkdtemp()
        if file is not None:
            folder = os.path.join(home, 'russetleaf')
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, 'console-session'), 'w', encoding='utf-8') as handle:
                handle.write(file)
        env = dict(os.environ, XDG_STATE_HOME=home)
        env.pop('RL_CONSOLE_TEST', None)
        if value is not None:
            env['RL_CONSOLE_TEST'] = value
        return subprocess.run([sys.executable, SPEC.origin, 'prompt'], input=json.dumps({'session_id': session}),
                              capture_output=True, text=True, env=env, timeout=30, check=False)

    def test_nothing_in_the_test_session(self):
        done = self.run_prompt('1', file=f'{self.SESSION}\ntest=1\n')
        self.assertEqual((done.returncode, done.stdout), (0, ''))

    def test_the_variable_alone_is_ignored(self):
        for file in (None, f'{self.SESSION}\ntest=0\n', 'another-session\ntest=1\n', f'{self.SESSION}\n'):
            done = self.run_prompt('1', file=file)
            context = json.loads(done.stdout)['hookSpecificOutput']['additionalContext']
            self.assertTrue(context.startswith('RL_CONSOLE_TEST=1 was ignored'), file)
            self.assertIn('Usage:', context, file)

    def test_state_is_shared_with_the_stop_hook(self):
        module = load_module(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {'RL_CONSOLE_TEST': '1'}):
            self.assertEqual(module.console_test_state(self.SESSION), 'ignored')
            module.STATE_DIR.mkdir(parents=True, exist_ok=True)
            (module.STATE_DIR / 'console-session').write_text(f'{self.SESSION}\ntest=1\n', encoding='utf-8')
            self.assertEqual(module.console_test_state(self.SESSION), 'exempt')
            self.assertEqual(module.console_test_state('other'), 'ignored')
            # The console session needs RL_CONSOLE=1 too (the console-session risk decision, C).
            self.assertFalse(module.is_console_session(self.SESSION))
        with mock.patch.dict(os.environ, {'RL_CONSOLE_TEST': ''}):
            self.assertIsNone(module.console_test_state(self.SESSION))

    def test_the_console_session_needs_the_match_and_the_variable(self):
        module = load_module(tempfile.mkdtemp())
        self.assertEqual(module.CONSOLE_ENV, 'RL_CONSOLE')
        with mock.patch.dict(os.environ, {'RL_CONSOLE': '1'}):
            # The variable without a file, or without a match: ignored.
            self.assertEqual(module.console_state(self.SESSION), 'ignored')
            module.STATE_DIR.mkdir(parents=True, exist_ok=True)
            (module.STATE_DIR / 'console-session').write_text(f'{self.SESSION}\ntest=0\n', encoding='utf-8')
            self.assertEqual(module.console_state(self.SESSION), 'console')
            self.assertTrue(module.is_console_session(self.SESSION))
            self.assertEqual(module.console_state('other'), 'ignored')
            self.assertEqual(module.console_state(None), 'ignored')
        for value in ('', '0', 'true', ' 1'):
            with mock.patch.dict(os.environ, {'RL_CONSOLE': value}):
                # The match without the variable: not a console session.
                self.assertIsNone(module.console_state(self.SESSION), value)
                self.assertFalse(module.is_console_session(self.SESSION), value)

    def test_the_line_in_any_other_session(self):
        for value in (None, '0', ''):
            done = self.run_prompt(value)
            self.assertEqual(done.returncode, 0, value)
            self.assertIn('Usage:', json.loads(done.stdout)['hookSpecificOutput']['additionalContext'], value)

    def test_the_name_matches_the_stop_hook(self):
        module = load_module(tempfile.mkdtemp())
        self.assertEqual(module.CONSOLE_TEST_ENV, 'RL_CONSOLE_TEST')
