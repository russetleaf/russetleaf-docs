# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/finance_report.py: the public spending page from a synthetic ledger.

Every figure, supplier and date here is made up; no real spending is read or written.
"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import finance_report as fr  # noqa: E402

HEADER = 'date,supplier,item,kind,budget,amount\n'

# A synthetic ledger: made-up suppliers and amounts, some with cents to test the rounding.
SYNTHETIC = HEADER + '\n'.join([
    '2026-11-03,Example Cloud,Compute plan,recurring,operating,41.37',
    '2026-11-09,Example AI,Build plan,recurring,development,200',
    '2026-11-21,Example Hardware,Mini computer serial XYZ,one-time,operating,"$1,299.99"',
    '2026-12-02,Example Cloud,Compute plan,recurring,operating,44.62',
    '2026-12-09,Example AI,Build plan,recurring,development,200',
    '2026-12-15,Example Domains,Domain renewal,yearly,operating,24',
    '2027-01-04,Example Cloud,Compute plan,recurring,operating,52.50',
    '2027-01-09,Example AI,Build plan,recurring,development,200',
    '2027-01-11,Example Verifier,Second verifier plan,recurring,development,20',
    '2027-01-12,Example Switch,Network switch,one-time,development,129.38',
    ',,,,,',
]) + '\n'

# Any date finer than a month: ISO days, US forms, and a month name followed by a day.
FINE_DATE = re.compile(
    r'\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}(/\d{2,4})?\b|'
    r'\b(' + '|'.join(fr.MONTHS) + r'|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)\.? \d{1,2}\b(?!\d)')
# Any figure with cents: a decimal point followed by digits after a digit.
CENTS = re.compile(r'\d\.\d')


def write(folder, text, name='ledger.csv'):
    path = Path(folder) / name
    path.write_text(text, encoding='utf-8')
    return path


def generate(ledger_text, month='2027-01'):
    """Run the program on a ledger outside any repository; return (exit code, page, stdout, stderr)."""
    with tempfile.TemporaryDirectory() as folder:
        ledger = write(folder, ledger_text)
        output = Path(folder) / 'out' / 'spending.md'
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fr.main(['--ledger', str(ledger), '--output', str(output), '--month', month])
        page = output.read_text(encoding='utf-8') if output.exists() else None
        return code, page, out.getvalue(), err.getvalue()


class TempOutsideRepoTest(unittest.TestCase):
    def setUp(self):
        # The tests assume the temporary folder is outside every Git repository.
        if fr.repository_of(tempfile.gettempdir()) is not None:
            self.skipTest('the temporary folder is inside a Git repository')


class PublishedContentTest(TempOutsideRepoTest):
    """What option B publishes, and nothing more."""

    def setUp(self):
        super().setUp()
        self.code, self.page, self.out, _ = generate(SYNTHETIC)

    def test_writes_the_page(self):
        self.assertEqual(self.code, 0)
        self.assertTrue(self.page.startswith('# Spending\n'))

    def test_no_date_finer_than_a_month(self):
        match = FINE_DATE.search(self.page)
        self.assertIsNone(match, f'the page holds a date finer than a month: {match and match.group(0)!r}')

    def test_no_figure_with_cents(self):
        match = CENTS.search(self.page)
        self.assertIsNone(match, f'the page holds a figure with cents: {match and match.group(0)!r}')

    def test_no_item_and_no_one_time_supplier(self):
        for private in ('Compute plan', 'Build plan', 'serial', 'Domain renewal', 'Network switch',
                        'Example Hardware', 'Example Switch', 'XYZ'):
            self.assertNotIn(private, self.page)

    def test_recurring_suppliers_are_shown(self):
        for supplier in ('Example Cloud', 'Example AI', 'Example Verifier', 'Example Domains'):
            self.assertIn(supplier, self.page)

    def test_one_time_purchases_one_line_per_budget_per_month(self):
        # November's $1,299.99 operating purchase, rounded, in the month's row, and January's switch.
        self.assertIn('| 2026-11 | $41 | $200 | $1,300 | $0 |', self.page)
        self.assertIn('| $129 |', self.page)

    def test_yearly_charge_is_spread_monthly(self):
        # $24 a year is $2 a month, in each of the 12 months from December.
        self.assertIn('| 2026-12 | Example Domains | Operating | $2 |', self.page)
        self.assertIn('| 2027-01 | Example Domains | Operating | $2 |', self.page)

    def test_latest_row_month_on_the_page_and_the_full_date_on_stdout(self):
        self.assertIn('**Latest bill or purchase in the ledger:** January 2027', self.page)
        self.assertIn('latest row in the ledger: 2027-01-12', self.out)

    def test_months_before_the_ceilings_have_no_comparison(self):
        self.assertIn('| 2026-12 | $47 | $200 |', self.page)

    def test_current_month_against_the_ceilings(self):
        # January: operating $52.50 + $2 = $54.50, rounded half up to $55; development $220.
        self.assertIn('| 2027-01 | $55 of $85 | $220 of $240 | $0 | $129 |', self.page)
        self.assertIn('## The current month: January 2027', self.page)

    def test_forecast_to_the_build_and_after(self):
        self.assertIn('| Each month, February 2027 to April 2027 | $55 of $85 | $220 of $240 | $275 |', self.page)
        self.assertIn('| The rest of the build, 3 months | $164 | $660 | $824 |', self.page)
        # After the build: operating $54.50 + $40 = $94.50, rounded to $95, against $130.
        self.assertIn('| Each month after the build | $95 of $130 | Closed | $95 |', self.page)


class CeilingFlagTest(TempOutsideRepoTest):
    def test_month_over_a_ceiling_is_flagged(self):
        ledger = HEADER + '2027-02-03,Example Cloud,Plan,recurring,operating,90\n'
        code, page, _, _ = generate(ledger, month='2027-02')
        self.assertEqual(code, 0)
        self.assertIn('$90 of $85, **over the ceiling**', page)

    def test_one_time_purchases_do_not_count_against_the_ceiling(self):
        ledger = HEADER + '2027-02-03,Example Shop,Computer,one-time,operating,900\n'
        _, page, _, _ = generate(ledger, month='2027-02')
        self.assertNotIn('over the ceiling', page)

    def test_after_the_build_the_operating_ceiling_is_130(self):
        self.assertEqual(fr.ceiling('operating', (2027, 5)), Decimal(130))
        self.assertIsNone(fr.ceiling('development', (2027, 5)))
        self.assertEqual(fr.ceiling('operating', (2027, 4)), Decimal(85))
        self.assertIsNone(fr.ceiling('operating', (2026, 12)))


class EmptyLedgerTest(TempOutsideRepoTest):
    def test_empty_ledger_says_no_spending_yet(self):
        code, page, out, _ = generate(HEADER)
        self.assertEqual(code, 0)
        self.assertIn('No spending is recorded yet', page)
        self.assertIn('the ledger holds no rows', out)

    def test_committed_page_matches_an_empty_ledger(self):
        # The page in the repo is the empty ledger's, apart from the month it was generated in.
        committed = fr.DEFAULT_OUTPUT.read_text(encoding='utf-8')
        if 'No spending is recorded yet' not in committed:
            self.skipTest('the committed page has been generated from the ledger')
        month = re.search(r'\*\*Page generated:\*\* (\w+) (\d{4})', committed)
        code, page, _, _ = generate(HEADER, month=f'{month.group(2)}-{fr.MONTHS.index(month.group(1)) + 1:02d}')
        self.assertEqual(code, 0)
        self.assertEqual(page, committed)


class RefusalTest(unittest.TestCase):
    def test_refuses_a_ledger_inside_a_git_repository(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '.git').mkdir()
            sub = Path(folder) / 'docs' / 'finance'
            sub.mkdir(parents=True)
            ledger = write(sub, SYNTHETIC)
            output = Path(folder) / 'spending.md'
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                code = fr.main(['--ledger', str(ledger), '--output', str(output)])
            self.assertEqual(code, 2)
            self.assertIn('refused', err.getvalue())
            self.assertFalse(output.exists())

    def test_refuses_inside_a_worktree_whose_git_is_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '.git').write_text('gitdir: /elsewhere\n', encoding='utf-8')
            ledger = write(folder, HEADER)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = fr.main(['--ledger', str(ledger), '--output', str(Path(folder) / 'o.md')])
            self.assertEqual(code, 2)

    def test_this_repository_is_found(self):
        self.assertIsNotNone(fr.repository_of(Path(__file__)))


class InvalidLedgerTest(TempOutsideRepoTest):
    def check_invalid(self, row, message):
        code, page, _, err = generate(HEADER + row + '\n')
        self.assertEqual(code, 1)
        self.assertIsNone(page)
        self.assertIn('row 2', err)
        self.assertIn(message, err)

    def test_bad_date(self):
        self.check_invalid('01/04/2027,Example,Plan,recurring,operating,10', 'date')

    def test_bad_kind(self):
        self.check_invalid('2027-01-04,Example,Plan,monthly,operating,10', 'kind')

    def test_bad_budget(self):
        self.check_invalid('2027-01-04,Example,Plan,recurring,ops,10', 'budget')

    def test_bad_amount(self):
        self.check_invalid('2027-01-04,Example,Plan,recurring,operating,ten', 'amount')

    def test_supplier_with_a_table_character(self):
        self.check_invalid('2027-01-04,Exa|mple,Plan,recurring,operating,10', 'supplier')

    def test_missing_column(self):
        code, _, _, err = generate('date,supplier,kind,budget,amount\n')
        self.assertEqual(code, 1)
        self.assertIn('item', err)

    def test_missing_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                code = fr.main(['--ledger', str(Path(folder) / 'none.csv'),
                                '--output', str(Path(folder) / 'o.md')])
            self.assertEqual(code, 1)
            self.assertIn('no ledger', err.getvalue())


class AmountTest(unittest.TestCase):
    def test_whole_dollars_and_cents(self):
        self.assertEqual(fr.parse_amount('130'), Decimal(130))
        self.assertEqual(fr.parse_amount('129.38'), Decimal('129.38'))
        self.assertEqual(fr.parse_amount('$1,299.00'), Decimal('1299.00'))
        self.assertEqual(fr.parse_amount('-12'), Decimal(-12))

    def test_rounding_is_half_up(self):
        self.assertEqual(fr.dollars(Decimal('129.50')), '$130')
        self.assertEqual(fr.dollars(Decimal('129.49')), '$129')
        self.assertEqual(fr.dollars(Decimal('-12.50')), '-$13')


if __name__ == '__main__':
    unittest.main()
