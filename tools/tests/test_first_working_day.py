# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/first_working_day.py: the month's first working day and the review's due state."""
import os
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import first_working_day as fwd  # noqa: E402


def at(year, month, day, hour=9):
    """Unix time of a New York wall-clock time."""
    return datetime(year, month, day, hour, tzinfo=fwd.ZONE).timestamp()


class FirstWorkingDayTest(unittest.TestCase):
    def test_january_2027_is_monday_the_4th(self):
        # Friday January 1 is New Year's Day, then a weekend.
        self.assertEqual(fwd.first_working_day(2027, 1), date(2027, 1, 4))

    def test_new_year_on_a_sunday_is_observed_on_monday(self):
        # 2023: January 1 is a Sunday, observed Monday January 2.
        self.assertEqual(fwd.first_working_day(2023, 1), date(2023, 1, 3))

    def test_new_year_on_a_saturday_is_observed_in_december(self):
        # 2022: January 1 is a Saturday, observed Friday December 31, 2021.
        self.assertEqual(fwd.first_working_day(2022, 1), date(2022, 1, 3))
        self.assertIn(date(2021, 12, 31), fwd.holidays(2021))
        self.assertFalse(fwd.is_working_day(date(2021, 12, 31)))

    def test_labor_day_on_the_first(self):
        # 2025: September 1 is Labor Day, a Monday.
        self.assertEqual(fwd.first_working_day(2025, 9), date(2025, 9, 2))

    def test_labor_day_after_a_weekend_start(self):
        # 2029: September 1 is a Saturday, Labor Day Monday the 3rd.
        self.assertEqual(fwd.first_working_day(2029, 9), date(2029, 9, 4))

    def test_weekend_start_without_a_holiday(self):
        # May 2027 starts on a Saturday.
        self.assertEqual(fwd.first_working_day(2027, 5), date(2027, 5, 3))

    def test_weekday_start(self):
        self.assertEqual(fwd.first_working_day(2027, 2), date(2027, 2, 1))

    def test_july_never_moves(self):
        for year in range(2026, 2060):
            self.assertLessEqual(fwd.first_working_day(year, 7).day, 3, year)

    def test_every_month_within_the_first_week(self):
        for year in range(2026, 2060):
            for month in range(1, 13):
                self.assertLessEqual(fwd.first_working_day(year, month).day, 7, (year, month))

    def test_is_first_working_day(self):
        self.assertTrue(fwd.is_first_working_day(date(2027, 1, 4)))
        self.assertFalse(fwd.is_first_working_day(date(2027, 1, 5)))
        self.assertFalse(fwd.is_first_working_day(date(2027, 1, 1)))

    def test_today_is_new_york(self):
        # 03:00 UTC on February 1 is still January 31 in New York.
        now = datetime(2027, 2, 1, 3, tzinfo=fwd.ZoneInfo('UTC')).timestamp()
        self.assertEqual(fwd.today(now), date(2027, 1, 31))


class ReviewDueTest(unittest.TestCase):
    def test_not_due_before_the_first_working_day(self):
        self.assertIsNone(fwd.review_due(at(2027, 1, 2), done='2026-12'))

    def test_due_on_the_first_working_day(self):
        self.assertEqual(fwd.review_due(at(2027, 1, 4), done='2026-12'), 'January 2027')

    def test_due_after_it_until_recorded(self):
        self.assertEqual(fwd.review_due(at(2027, 1, 20), done='2026-12'), 'January 2027')
        self.assertIsNone(fwd.review_due(at(2027, 1, 20), done='2027-01'))

    def test_next_month_due_again(self):
        self.assertEqual(fwd.review_due(at(2027, 2, 1), done='2027-01'), 'February 2027')

    def test_reads_the_done_file(self):
        with tempfile.TemporaryDirectory() as state, mock.patch.dict(os.environ, {'XDG_STATE_HOME': state}):
            self.assertEqual(fwd.review_due(at(2027, 1, 4)), 'January 2027')
            fwd.record_done(date(2027, 1, 4))
            with open(os.path.join(state, 'russetleaf', 'budget-review-done'), encoding='utf-8') as f:
                self.assertEqual(f.read(), '2027-01\n')
            self.assertIsNone(fwd.review_due(at(2027, 1, 4)))


class MainTest(unittest.TestCase):
    def test_exit_codes(self):
        self.assertEqual(fwd.main(['--date', '2027-01-04']), 0)
        self.assertEqual(fwd.main(['--date', '2027-01-05']), 1)
        self.assertEqual(fwd.main(['--date', '2027-01-01']), 1)

    def test_bad_argument(self):
        with mock.patch('sys.stderr'):
            self.assertEqual(fwd.main(['--when']), 2)
            self.assertEqual(fwd.main(['--date', 'not-a-date']), 2)

    def test_record_done(self):
        with tempfile.TemporaryDirectory() as state, mock.patch.dict(os.environ, {'XDG_STATE_HOME': state}), \
                mock.patch('sys.stdout'):
            self.assertEqual(fwd.main(['--record-done', '--date', '2027-03-02']), 0)
            self.assertEqual(fwd.read_done(), '2027-03')


if __name__ == '__main__':
    unittest.main()
