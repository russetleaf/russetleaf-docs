#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Write the project's public spending page from the private spending ledger.

The operator answered the brief on the ledger's publication on 2027-01-01 with **B, monthly totals
in public, the per-purchase ledger private** ([decision log](../docs/phase-1-russetleaf-dev/plan.md#decision-log),
2027-01-01). The ledger is a Google Sheet in the project's Google Workspace Drive, classed
**Internal** by the [security policy](../docs/security/policy.md#information-classification);
the operator exports it as CSV to `~/.local/share/russetleaf/finance/ledger.csv` on the
workstation, outside every repository ([spending ledger setup
guide](../docs/phase-1-russetleaf-dev/setup/spending-ledger.md)). This program reads that file
and writes one page, `docs/finance/spending.md`, which holds only what option B publishes.

The ledger: a CSV file with a header row naming these columns, in any order, and one row per bill
or purchase:

- `date`: the day of the bill or purchase, `YYYY-MM-DD`.
- `supplier`: the supplier's name, as the supplier register writes it (Anthropic, GitHub).
- `item`: what was bought (the plan, the computer); never published.
- `kind`: `recurring` for a monthly bill, `yearly` for a recurring yearly charge (such as the
  domain's renewal), which is spread over the 12 months from its month, since ADR 1072 says a
  yearly charge "stays a recurring cost, shown monthly", and `one-time` for a purchase such as
  hardware, which sits outside both monthly ceilings.
- `budget`: `operating` or `development`, by ADR 1072's classification rule.
- `amount`: US dollars with tax, whole dollars as the operator enters them ($130 rather than
  $129.38), or with cents; a leading `$` and thousands commas, as a currency-formatted cell
  exports them, are accepted, and a negative amount is a refund or a credit.

Blank rows are skipped. A row that breaks these rules stops the run with its row number, and the
page is not written.

The page, `docs/finance/spending.md`, holds:

- **Recurring costs:** one total per supplier and budget per month; a yearly charge appears as its
  monthly twelfth.
- **One-time purchases:** one total per budget per month, with no supplier, no item and no date.
- **Each month against its ceilings:** the recurring totals of each budget against the ceilings
  in `CEILINGS` below, flagged when over; the ceilings apply from `CEILINGS_FROM`, the month
  ADR 1072 set them, and earlier months are shown without a comparison.
- **The current month** (in New York time, ADR 1062; `--month` sets another) against the
  ceilings, as billed so far and as forecast for the whole month.
- **A forecast** from the recurring rows, each supplier's and budget's monthly total in its latest
  billed month, counted while that month is the ledger's latest month or the one before (a bill
  not yet arrived): each month to the end of the build, Phase 3's forecast finish in April 2027,
  and the steady state after it, where the development budget closes and ADR 1072's Pro-tier
  plans (`AFTER_BUILD_ADDED`) join the operating budget.
- **The month of the ledger's latest row,** so a stale export shows; the full date of that row
  is printed on standard output for the operator only.

Every figure is rounded to the whole dollar (half up) after the exact amounts are added, so a
total can differ by $1 from the sum of the rounded figures above it. The page holds no date finer
than a month, no item and no cents; its test in `tools/tests/test_finance_report.py` fails if it
does.

The program refuses to read a ledger inside a Git repository (any folder above it, the file's
own included, that holds `.git`), so the private ledger is never committed by mistake, and
exits 2; it exits 1 on an invalid ledger, and 0 once the page is written.

Usage: `python3 tools/finance_report.py [--ledger <path>] [--output <path>] [--month YYYY-MM]`.
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------------------------
# The budgets, from ADR 1072, "The ceilings" and decision 5
# (docs/phase-1-russetleaf-dev/adr/1072-project-budgets.md). A change there changes these.
# ---------------------------------------------------------------------------------------------
CEILINGS = {
    # The operating ceiling during the build (decision 3, C).
    'operating': Decimal(85),
    # The development ceiling (decision 4, A); the budget closes with the build (decision 5, A).
    'development': Decimal(240),
}
# The operating ceiling after the build (decision 3, C).
OPERATING_AFTER_BUILD = Decimal(130)
# The month the ceilings were set.
CEILINGS_FROM = (2027, 1)
# The last month of the build: Phase 3's forecast finish, Fri, Apr 16, 2027 (the roadmap; ADR
# 1072, decision 5: the development budget closes when the last planned phase closes).
BUILD_LAST_MONTH = (2027, 4)
# The Pro-tier plans that join the operating budget after the build (ADR 1072, "The ceilings"):
# Claude Pro $20, and ChatGPT Plus $20 moved from the development budget. ChatGPT Plus's
# development row ends with the development budget, so it is counted here once.
AFTER_BUILD_ADDED = Decimal(40)
# ---------------------------------------------------------------------------------------------

ZONE = ZoneInfo('America/New_York')
REPO = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER = Path('~/.local/share/russetleaf/finance/ledger.csv').expanduser()
DEFAULT_OUTPUT = REPO / 'docs' / 'finance' / 'spending.md'
COLUMNS = ('date', 'supplier', 'item', 'kind', 'budget', 'amount')
KINDS = ('one-time', 'recurring', 'yearly')
BUDGETS = ('operating', 'development')
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
          'September', 'October', 'November', 'December')


class LedgerError(ValueError):
    """An invalid ledger: a missing column or a row that breaks the rules above."""


class InsideRepository(RuntimeError):
    """The ledger path is inside a Git repository."""


def repository_of(path):
    """The folder holding `.git` at or above `path`, or None."""
    current = Path(path).expanduser().resolve()
    for folder in (current, *current.parents):
        if (folder / '.git').exists():
            return folder
    return None


def whole(amount):
    """`amount` rounded half up to the whole dollar, as an int."""
    return int(amount.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def dollars(amount):
    """`$1,234` from an exact amount, rounded to the whole dollar; a negative one as `-$12`."""
    value = whole(amount)
    return f'-${-value:,}' if value < 0 else f'${value:,}'


def month_name(month):
    """`January 2027` from (2027, 1)."""
    return f'{MONTHS[month[1] - 1]} {month[0]}'


def month_iso(month):
    """`2027-01` from (2027, 1)."""
    return f'{month[0]:04d}-{month[1]:02d}'


def add_months(month, count):
    """The month `count` months after `month`."""
    index = month[0] * 12 + month[1] - 1 + count
    return (index // 12, index % 12 + 1)


def months_between(first, last):
    """Every month from `first` to `last`, both included."""
    result, month = [], first
    while month <= last:
        result.append(month)
        month = add_months(month, 1)
    return result


def parse_amount(text):
    """A Decimal from `130`, `129.38`, `$1,299.00` or `-12`; LedgerError otherwise."""
    cleaned = text.strip().replace(',', '')
    negative = cleaned.startswith('-')
    cleaned = cleaned.lstrip('-').lstrip('$')
    if not re.fullmatch(r'\d+(\.\d{1,2})?', cleaned):
        raise LedgerError('amount is not a number of dollars')
    try:
        value = Decimal(cleaned)
    except InvalidOperation as error:
        raise LedgerError('amount is not a number of dollars') from error
    return -value if negative else value


def read_ledger(path):
    """The ledger's rows as dicts (date, supplier, kind, budget, amount); `item` is read and dropped."""
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        header = [name.strip().lower() for name in reader.fieldnames or []]
        missing = [name for name in COLUMNS if name not in header]
        if missing:
            raise LedgerError(f'the header row lacks the column(s): {", ".join(missing)}')
        reader.fieldnames = header
        for number, raw in enumerate(reader, start=2):
            values = {key: (raw.get(key) or '').strip() for key in COLUMNS}
            if not any(values.values()):
                continue
            try:
                rows.append(parse_row(values))
            except LedgerError as error:
                raise LedgerError(f'row {number}: {error}') from None
    return rows


def parse_row(values):
    """One checked row; LedgerError names the first rule it breaks."""
    try:
        day = date.fromisoformat(values['date'])
    except ValueError:
        raise LedgerError('date is not YYYY-MM-DD') from None
    supplier = values['supplier']
    if not supplier:
        raise LedgerError('supplier is empty')
    if re.search(r'[|<>\[\]`*_\\]', supplier):
        raise LedgerError('supplier holds a character the page cannot show: | < > [ ] ` * _ \\')
    kind = values['kind'].lower()
    if kind not in KINDS:
        raise LedgerError(f'kind is not one of: {", ".join(KINDS)}')
    budget = values['budget'].lower()
    if budget not in BUDGETS:
        raise LedgerError(f'budget is not one of: {", ".join(BUDGETS)}')
    return {'date': day, 'supplier': supplier, 'kind': kind, 'budget': budget,
            'amount': parse_amount(values['amount'])}


def summarize(rows):
    """Totals by month: recurring[(month)][(supplier, budget)] and one_time[(month)][budget].

    A yearly row adds its twelfth to each of the 12 months from its own.
    """
    recurring = defaultdict(lambda: defaultdict(Decimal))
    one_time = defaultdict(lambda: defaultdict(Decimal))
    for row in rows:
        month = (row['date'].year, row['date'].month)
        key = (row['supplier'], row['budget'])
        if row['kind'] == 'recurring':
            recurring[month][key] += row['amount']
        elif row['kind'] == 'yearly':
            for step in range(12):
                recurring[add_months(month, step)][key] += row['amount'] / 12
        else:
            one_time[month][row['budget']] += row['amount']
    return recurring, one_time


def run_rate(rows):
    """The forecast's monthly amount per (supplier, budget), from the recurring and yearly rows.

    A monthly series counts with its total in its latest billed month, while that month is the
    ledger's latest month or the one before it; a yearly charge counts as its twelfth, renewed.
    """
    if not rows:
        return {}
    latest = max((row['date'].year, row['date'].month) for row in rows)
    window = (add_months(latest, -1), latest)
    monthly = defaultdict(lambda: defaultdict(Decimal))
    yearly = {}
    for row in rows:
        key = (row['supplier'], row['budget'])
        month = (row['date'].year, row['date'].month)
        if row['kind'] == 'recurring':
            monthly[key][month] += row['amount']
        elif row['kind'] == 'yearly':
            if key not in yearly or row['date'] >= yearly[key][0]:
                yearly[key] = (row['date'], row['amount'] / 12)
    rate = defaultdict(Decimal)
    for key, by_month in monthly.items():
        last = max(by_month)
        if last in window:
            rate[key] += by_month[last]
    for key, (_, twelfth) in yearly.items():
        rate[key] += twelfth
    return dict(rate)


def budget_totals(by_key):
    """{budget: total} from {(supplier, budget): amount}."""
    totals = {budget: Decimal(0) for budget in BUDGETS}
    for (_, budget), amount in by_key.items():
        totals[budget] += amount
    return totals


def ceiling(budget, month):
    """The ceiling of `budget` in `month`, or None before the ceilings or after the development
    budget closes."""
    if month < CEILINGS_FROM:
        return None
    if month > BUILD_LAST_MONTH:
        return OPERATING_AFTER_BUILD if budget == 'operating' else None
    return CEILINGS[budget]


def against(amount, limit):
    """`$80 of $85` or `$90 of $85, **over**`, or the amount alone with no ceiling."""
    if limit is None:
        return dollars(amount)
    text = f'{dollars(amount)} of {dollars(limit)}'
    return f'{text}, **over the ceiling**' if whole(amount) > whole(limit) else text


def render(rows, current):
    """The page's Markdown for the ledger `rows`, with `current` as the current month."""
    recurring, one_time = summarize(rows)
    lines = [
        '# Spending',
        '',
        '<!-- Generated by tools/finance_report.py from the private spending ledger; do not edit by hand. -->',
        '',
        'What the project has spent, by month, against the two budgets of '
        '[ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md). Recurring costs are '
        'one total per supplier a month, one-time purchases one total per budget a month, and '
        'every figure is rounded to the whole dollar; the ledger behind it is private ([budget '
        'and spending](index.md)). One-time purchases sit outside both monthly ceilings.',
        '',
    ]
    if not rows:
        lines += [
            'No spending is recorded yet: the ledger holds no rows.',
            '',
            f'- **Page generated:** {month_name(current)}',
            '',
        ]
        return '\n'.join(lines)
    latest_row = max(row['date'] for row in rows)
    latest = (latest_row.year, latest_row.month)
    first = min((row['date'].year, row['date'].month) for row in rows)
    months = months_between(first, max(latest, current))
    lines += [
        f'- **Latest bill or purchase in the ledger:** {month_name(latest)}',
        f'- **Page generated:** {month_name(current)}',
        '',
        '<!-- vale off -->',
        '<!-- Supplier names come from the ledger, as the supplier register writes them. -->',
        '',
    ]
    lines += current_section(recurring, rows, current, latest)
    lines += forecast_section(rows, current)
    lines += history_section(recurring, one_time, months)
    lines += ['<!-- vale on -->', '']
    return '\n'.join(lines)


def current_section(recurring, rows, current, latest):
    """The current month against the ceilings: billed so far, and forecast for the whole month."""
    billed = budget_totals(recurring.get(current, {}))
    rate = budget_totals(run_rate(rows))
    lines = [
        f'## The current month: {month_name(current)}',
        '',
        '| Budget | Recurring, billed so far | Recurring, forecast for the month | One-time purchases |',
        '|---|---|---|---|',
    ]
    one_time = summarize(rows)[1].get(current, {})
    for budget in BUDGETS:
        limit = ceiling(budget, current)
        forecast = max(billed[budget], rate[budget]) if current >= latest else billed[budget]
        lines.append(f'| {budget.capitalize()} | {against(billed[budget], limit)} | '
                     f'{against(forecast, limit)} | {dollars(one_time.get(budget, Decimal(0)))} |')
    lines.append('')
    return lines


def forecast_section(rows, current):
    """The forecast from the recurring rows to the build's end and after it."""
    rate = run_rate(rows)
    lines = ['## Forecast', '']
    if not rate:
        return lines + ['No recurring rows are recorded yet, so there is no forecast.', '']
    totals = budget_totals(rate)
    rest = months_between(add_months(current, 1), BUILD_LAST_MONTH)
    lines += [
        'Each supplier\'s monthly total in its latest billed month, continued. The development '
        'budget closes with the build, and the Pro-tier plans of '
        '[ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md) '
        f'({dollars(AFTER_BUILD_ADDED)} a month) join the operating budget after it.',
        '',
        '| Period | Operating | Development | Total |',
        '|---|---|---|---|',
    ]
    if rest:
        span = month_name(rest[0]) if len(rest) == 1 else (
            f'{month_name(rest[0])} to {month_name(rest[-1])}')
        lines.append(
            f'| Each month, {span} | {against(totals["operating"], CEILINGS["operating"])} | '
            f'{against(totals["development"], CEILINGS["development"])} | '
            f'{dollars(totals["operating"] + totals["development"])} |')
        lines.append(
            f'| The rest of the build, {len(rest)} month{"s" if len(rest) != 1 else ""} | '
            f'{dollars(totals["operating"] * len(rest))} | '
            f'{dollars(totals["development"] * len(rest))} | '
            f'{dollars((totals["operating"] + totals["development"]) * len(rest))} |')
    after = totals['operating'] + AFTER_BUILD_ADDED
    lines.append(f'| Each month after the build | {against(after, OPERATING_AFTER_BUILD)} | '
                 f'Closed | {dollars(after)} |')
    lines += ['', '| Supplier | Budget | Each month |', '|---|---|---|']
    for (supplier, budget), amount in sorted(rate.items(), key=lambda item: (item[0][0].lower(), item[0][1])):
        lines.append(f'| {supplier} | {budget.capitalize()} | {dollars(amount)} |')
    lines.append('')
    return lines


def history_section(recurring, one_time, months):
    """Each month, newest first: the budgets against their ceilings, then the supplier totals."""
    lines = ['## By month', '', '| Month | Operating, recurring | Development, recurring | '
             'One-time, operating | One-time, development |', '|---|---|---|---|---|']
    for month in reversed(months):
        totals = budget_totals(recurring.get(month, {}))
        extra = one_time.get(month, {})
        lines.append(
            f'| {month_iso(month)} | {against(totals["operating"], ceiling("operating", month))} | '
            f'{against(totals["development"], ceiling("development", month))} | '
            f'{dollars(extra.get("operating", Decimal(0)))} | '
            f'{dollars(extra.get("development", Decimal(0)))} |')
    lines.append('')
    if months[0] < CEILINGS_FROM:
        lines += [f'Months before {month_name(CEILINGS_FROM)}, when '
                  '[ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md) set the '
                  'ceilings, are shown without a comparison.', '']
    lines += ['## Recurring costs by supplier', '',
              '| Month | Supplier | Budget | Amount |', '|---|---|---|---|']
    for month in reversed(months):
        for (supplier, budget), amount in sorted(recurring.get(month, {}).items(),
                                                 key=lambda item: (item[0][0].lower(), item[0][1])):
            lines.append(f'| {month_iso(month)} | {supplier} | {budget.capitalize()} | {dollars(amount)} |')
    lines.append('')
    return lines


def parse_month(text):
    """(year, month) from `YYYY-MM`."""
    match = re.fullmatch(r'(\d{4})-(\d{2})', text)
    if not match or not 1 <= int(match.group(2)) <= 12:
        raise argparse.ArgumentTypeError('expected YYYY-MM')
    return (int(match.group(1)), int(match.group(2)))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Write docs/finance/spending.md from the private spending ledger.')
    parser.add_argument('--ledger', type=Path, default=DEFAULT_LEDGER, help='the exported ledger CSV')
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT, help='the page to write')
    parser.add_argument('--month', type=parse_month, help='the current month, YYYY-MM (default: now, New York)')
    args = parser.parse_args(argv)
    ledger = args.ledger.expanduser()
    repository = repository_of(ledger)
    if repository is not None:
        print(f'finance_report: refused: the ledger {ledger} is inside the Git repository {repository}; '
              'keep it in ~/.local/share/russetleaf/finance/, outside every repository', file=sys.stderr)
        return 2
    try:
        rows = read_ledger(ledger)
    except FileNotFoundError:
        print(f'finance_report: no ledger at {ledger}; export it as the spending ledger setup guide says',
              file=sys.stderr)
        return 1
    except LedgerError as error:
        print(f'finance_report: invalid ledger {ledger}: {error}', file=sys.stderr)
        return 1
    now = datetime.now(ZONE)
    current = args.month or (now.year, now.month)
    page = render(rows, current)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding='utf-8')
    if rows:
        print(f'latest row in the ledger: {max(row["date"] for row in rows).isoformat()}')
    else:
        print('the ledger holds no rows')
    print(f'wrote {args.output}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
