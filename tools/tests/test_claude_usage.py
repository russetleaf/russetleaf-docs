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
        self.assertEqual(line, '5h 42% (resets 23:20) · 7d 12% (resets 2026-12-29 23:20) · stop agents at 90%')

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
        self.assertNotIn('AT OR ABOVE', text)
        at = self.mod.save(payload(pct=90), 1798500000)
        self.assertIn('AT OR ABOVE THE THRESHOLD (five-hour)', self.mod.prompt_context(at, 90, 1798500000))

    def test_weekly_only_plan(self):
        weekly = {'rate_limits': {'seven_day': {'used_percentage': 91, 'resets_at': RESET + 86400}}}
        record = self.mod.save(weekly, 1798500000)
        self.assertIsNone(record['five_hour_used_percentage'])
        text = self.mod.prompt_context(record, 90, 1798500000)
        self.assertIn('five-hour not reported', text)
        self.assertIn('AT OR ABOVE THE THRESHOLD (seven-day)', text)
        self.assertIn('one minute after 2026-12-29 23:20 New York', text)
        self.assertEqual(self.mod.status_line(record, 90), '7d 91% (resets 2026-12-29 23:20) · stop agents at 90%')

    def test_weekly_below_five_hour_absent(self):
        record = self.mod.save({'rate_limits': {'seven_day': {'used_percentage': 40, 'resets_at': RESET}}}, 0)
        self.assertNotIn('AT OR ABOVE', self.mod.prompt_context(record, 90, 0))

    def test_pace_windows(self):
        # An hour before the five-hour reset: 80% elapsed, target 68%; the seven-day window
        # resets a day later, 90000 s of 604800 left: 85.1% elapsed, target 72%.
        record = self.mod.save(payload(), 1798500000)
        paces = {p[0]: p[1:] for p in self.mod.pace_windows(record, RESET - 3600)}
        self.assertAlmostEqual(paces['five-hour'][1], 80.0)
        self.assertAlmostEqual(paces['five-hour'][2], 68.0)
        self.assertAlmostEqual(paces['seven-day'][2], (1 - 90000 / 604800) * 85)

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
                               'Pace 5h U42%/T80% ▼ · 7d U12%/T85% ▼ · stop agents at 90%')

    def test_pace_segment_t_is_elapsed_and_arrow_uses_target(self):
        # T shows the elapsed share (80%); the arrow compares usage with 85% of it (68%).
        record = self.mod.save(payload(pct=70.0, seven=80.0), 1798500000)
        self.assertEqual(self.mod.pace_segment(record, RESET - 3600), 'Pace 5h U70%/T80% = · 7d U80%/T85% ▲')

    def test_pace_segment_empty_without_windows(self):
        record = self.mod.save(payload(), 1798500000)
        self.assertEqual(self.mod.pace_segment(record, RESET + 86400), '')
        self.assertNotIn('Pace', self.mod.status_line(record, 90, RESET + 86400))

    def test_bad_values_ignored(self):
        self.assertIsNone(self.mod.save({'rate_limits': {'five_hour': {'used_percentage': 'x'}}}, 0))
        self.assertEqual(self.mod.window('nope', 'five_hour'), (None, None))


if __name__ == '__main__':
    unittest.main()
