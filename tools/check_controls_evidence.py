#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Check the statuses and evidence links in the statement of applicability and its appendices.

Reads every Markdown table that has a Status column in docs/security/controls-matrix.md and its
appendices (docs/security/controls-matrix-*.md), as the Phase 1 step 8.5 spec asks, and fails
(exit 1) when:

- a row has no status, or one outside the file's list (a caveat in brackets may follow the
  status, as in "Implemented (in force once the rulesets are applied)"): the statement and the CIS appendix use
  Planned, Partly implemented, Implemented, Evidenced and Not applicable; the other appendices
  use Met, Partly met, Not met and Not applicable;
- an Evidenced or Met row has no link in its Evidence cell (or the table has no Evidence column);
- a relative link in the file points to a file that does not exist;
- a Not applicable row gives no reason in its Implemented by (or Reason) cell.

With --online it also requests each absolute https:// link in the Evidence cells (each address
once) and reports those that do not answer with a status below 400, so evidence that moved in
another repository is found before the yearly self-assessment.

Usage: tools/check_controls_evidence.py [--online] [files...]
       (default: docs/security/controls-matrix.md and docs/security/controls-matrix-*.md)
"""
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STATEMENT_STATUSES = ('Planned', 'Partly implemented', 'Implemented', 'Evidenced', 'Not applicable')
MAPPING_STATUSES = ('Met', 'Partly met', 'Not met', 'Not applicable')
STATEMENT_FILES = ('controls-matrix.md', 'controls-matrix-cis.md')
NEEDS_EVIDENCE = ('Evidenced', 'Met')
REASON_COLUMNS = ('Implemented by', 'Reason')
EMPTY = ('', '-', '—', '–')

CELL_SPLIT = re.compile(r'(?<!\\)\|')
SEPARATOR = re.compile(r'^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$')
LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)\)')


def cells(line):
    """Split a table row into its stripped cells, keeping escaped pipes inside a cell."""
    parts = CELL_SPLIT.split(line.strip())
    if parts and parts[0].strip() == '':
        parts = parts[1:]
    if parts and parts[-1].strip() == '':
        parts = parts[:-1]
    return [part.strip() for part in parts]


def parse_tables(text):
    """Return [(header, [(line number, {column: cell})])] for each table with a Status column."""
    tables = []
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if (line.lstrip().startswith('|') and index + 1 < len(lines)
                and SEPARATOR.match(lines[index + 1].strip())):
            header = cells(line)
            rows = []
            index += 2
            while index < len(lines) and lines[index].lstrip().startswith('|'):
                values = cells(lines[index])
                values += [''] * (len(header) - len(values))
                rows.append((index + 1, dict(zip(header, values))))
                index += 1
            if 'Status' in header:
                tables.append((header, rows))
            continue
        index += 1
    return tables


def status_of(cell):
    """The status written in a cell, without bold markers or a caveat in brackets after it
    (such as "Implemented (in force once the rulesets are applied)")."""
    return cell.replace('**', '').split('(', 1)[0].strip()


def allowed_statuses(path):
    return STATEMENT_STATUSES if Path(path).name in STATEMENT_FILES else MAPPING_STATUSES


def relative_link_problems(path, text):
    problems = []
    for number, line in enumerate(text.splitlines(), start=1):
        for target in LINK.findall(line):
            if re.match(r'^[a-z][a-z0-9+.-]*:', target, re.IGNORECASE) or target.startswith('#'):
                continue
            file_part = target.split('#', 1)[0]
            if file_part and not (Path(path).parent / file_part).exists():
                problems.append(f'{path}: line {number}: the link to {file_part} points to a file '
                                'that does not exist')
    return problems


def row_problems(path, header, number, row, allowed):
    where = f'{path}: line {number}'
    status = status_of(row.get('Status', ''))
    if not status:
        return [f'{where}: the row has no status (one of: {", ".join(allowed)})']
    if status not in allowed:
        return [f"{where}: status '{status}' is not one of: {', '.join(allowed)}"]
    if status in NEEDS_EVIDENCE:
        if 'Evidence' not in header:
            return [f'{where}: the row is {status} but its table has no Evidence column']
        if not LINK.search(row['Evidence']):
            return [f'{where}: the row is {status} but its Evidence cell has no link']
    if status == 'Not applicable':
        reasons = [row.get(column, '') for column in REASON_COLUMNS]
        if all(reason.strip() in EMPTY for reason in reasons):
            return [f'{where}: the row is Not applicable but gives no reason '
                    f'(in its {" or ".join(REASON_COLUMNS)} cell)']
    return []


def check_text(path, text):
    allowed = allowed_statuses(path)
    problems = []
    for header, rows in parse_tables(text):
        for number, row in rows:
            problems += row_problems(path, header, number, row, allowed)
    return problems + relative_link_problems(path, text)


def check_file(path):
    return check_text(path, Path(path).read_text(encoding='utf-8'))


def fetch_status(url):
    """The HTTP status a HEAD request to url answers with (0 when it cannot be reached)."""
    request = urllib.request.Request(url, method='HEAD',
                                     headers={'User-Agent': 'check-controls-evidence'})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 (https only)
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError):
        return 0


def online_problems(texts, fetch):
    """Request each https:// link in the Evidence cells of {path: text} once; report failures."""
    answers = {}
    problems = []
    for path, text in texts.items():
        for _header, rows in parse_tables(text):
            for number, row in rows:
                for url in LINK.findall(row.get('Evidence', '')):
                    if not url.startswith('https://'):
                        continue
                    if url not in answers:
                        answers[url] = fetch(url)
                    if not 0 < answers[url] < 400:
                        problems.append(f'{path}: line {number}: {url} answered {answers[url]}')
    return problems


def default_files():
    folder = REPO / 'docs' / 'security'
    return [folder / 'controls-matrix.md'] + sorted(folder.glob('controls-matrix-*.md'))


def main(argv):
    online = '--online' in argv
    names = [arg for arg in argv if arg != '--online']
    files = [Path(name) for name in names] if names else default_files()
    texts = {path: path.read_text(encoding='utf-8') for path in files if path.is_file()}
    problems = [problem for path, text in texts.items() for problem in check_text(path, text)]
    for problem in problems:
        print(problem)
    print(f'{len(problems)} problem(s) in {len(texts)} file(s)')
    broken = []
    if online:
        broken = online_problems(texts, fetch_status)
        for problem in broken:
            print(problem)
        print(f'{len(broken)} broken link(s)')
    return 1 if problems or broken else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
