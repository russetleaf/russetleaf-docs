# This program is licensed under the terms of the GNU General Public License v3.0.
"""The change under review: its diff, its changed paths, the split file by file and the scan.

The spec's Input: `--base <ref> --head <ref>` in a clean working tree, the diff being
`git diff <base>...<head>`, or `--diff <file>` holding a unified diff. The changed paths include
a rename's old path, as the merge gate counts them, so moving a production file out of a
production folder is still production.

The secret scan (the spec's "What rl-cross-review never does": "the diff is scanned with `gitleaks`
... and a run on a diff where it finds anything is refused") runs `gitleaks stdin` with the
built-in rules on the diff and on the pull request's body, each of which is sent to the
provider. It runs from an empty temporary folder, with `--ignore-gitleaks-allow`, and with an
environment built from SCAN_ENV_KEEP only (no GITLEAKS_CONFIG or GITLEAKS_CONFIG_TOML, and HOME
the empty folder): gitleaks otherwise reads `.gitleaks.toml` and `.gitleaksignore` from the
folder it runs in, a configuration named by its environment, and `gitleaks:allow` comments, so a
branch under review could switch off the scan of its own diff. A scanner that cannot run
refuses the run (fail closed).
"""
import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path

GIT_TIMEOUT_SECONDS = 60
SCAN_TIMEOUT_SECONDS = 120
FILE_HEADER = re.compile(r'^diff --git ', re.M)
SCAN_ENV_KEEP = ('PATH', 'LANG', 'LC_ALL')


class ChangeError(Exception):
    """The change cannot be read, or the run on it is refused."""


def git(clone, *args):
    """Return the standard output of `git <args>` in `clone`; a failure is a ChangeError."""
    try:
        result = subprocess.run(['git', '-C', str(clone), *args], capture_output=True, text=True,
                                stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT_SECONDS,
                                check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ChangeError(f'git {args[0]} could not run ({error})') from None
    if result.returncode != 0:
        detail = (result.stderr.strip().splitlines() or ['no message'])[-1]
        raise ChangeError(f'git {" ".join(args[:2])} failed ({detail[:200]})')
    return result.stdout


def require_clean_tree(clone):
    """Refuse a working tree with changes, since the review is of commits only."""
    if git(clone, 'status', '--porcelain', '--untracked-files=no').strip():
        raise ChangeError('the working tree has uncommitted changes; commit or set them aside '
                          'first, since --base and --head review commits only')


def parse_name_status(text):
    """Return every path in `git diff --name-status -z -M` output, a rename's old path too."""
    fields = text.split('\0')
    paths, index = [], 0
    while index < len(fields) and fields[index]:
        status = fields[index]
        count = 2 if status[:1] in ('R', 'C') else 1
        paths.extend(fields[index + 1:index + 1 + count])
        index += 1 + count
    return [path for path in paths if path]


def from_refs(clone, base, head):
    """Return (diff text, changed paths, base commit, head commit) for `base...head`."""
    require_clean_tree(clone)
    base_sha = git(clone, 'rev-parse', '--verify', f'{base}^{{commit}}').strip()
    head_sha = git(clone, 'rev-parse', '--verify', f'{head}^{{commit}}').strip()
    text = git(clone, 'diff', '--no-color', '--no-ext-diff', '-M', f'{base_sha}...{head_sha}')
    paths = parse_name_status(git(clone, 'diff', '--name-status', '-z', '-M',
                                  f'{base_sha}...{head_sha}'))
    return text, paths, base_sha, head_sha


def unquote(path):
    """Return a diff header path without Git's quotes and its `a/` or `b/` prefix."""
    path = path.strip()
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1].encode('latin-1', 'backslashreplace').decode('unicode_escape')
        path = path.encode('latin-1', 'replace').decode('utf-8', 'replace')
    if path.startswith(('a/', 'b/')):
        path = path[2:]
    return path


def paths_from_diff(text):
    """Return the paths a unified diff touches: `---` and `+++` lines, and renames' and copies'
    `from` and `to` lines (a pure rename has no `---` line)."""
    paths = []
    for line in text.splitlines():
        for prefix in ('--- ', '+++ '):
            if line.startswith(prefix):
                name = line[len(prefix):].split('\t')[0]
                if name.strip() != '/dev/null':
                    paths.append(unquote(name))
        for prefix in ('rename from ', 'rename to ', 'copy from ', 'copy to '):
            if line.startswith(prefix):
                paths.append(unquote(line[len(prefix):]))
    unique = []
    for path in paths:
        if path and path not in unique:
            unique.append(path)
    return unique


def from_file(path):
    """Return (diff text, changed paths, SHA-256 of the file) for a unified diff file."""
    try:
        data = Path(path).read_bytes()
    except OSError as error:
        raise ChangeError(f'{path} could not be read ({error})') from None
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise ChangeError(f'{path} is not UTF-8 text') from None
    paths = paths_from_diff(text)
    if not paths:
        raise ChangeError(f'{path} holds no unified diff')
    return text, paths, hashlib.sha256(data).hexdigest()


def split_by_file(text):
    """Return [(path, part)] with one part per file of a Git diff; a diff with no `diff --git`
    headers is one part."""
    starts = [match.start() for match in FILE_HEADER.finditer(text)]
    if not starts:
        return [(None, text)]
    parts = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(text)
        part = text[start:end]
        names = paths_from_diff(part)
        parts.append((names[-1] if names else None, part))
    return parts


def scan_secrets(text, gitleaks='gitleaks'):
    """Refuse a text (the diff, or the pull request body) in which gitleaks finds a secret, or
    that it cannot scan (fail closed)."""
    with tempfile.TemporaryDirectory(prefix='rl-cross-review-scan-') as empty:
        env = {key: os.environ[key] for key in SCAN_ENV_KEEP if key in os.environ}
        env['HOME'] = empty
        try:
            result = subprocess.run(
                [gitleaks, 'stdin', '--no-banner', '--redact', '--ignore-gitleaks-allow',
                 '--gitleaks-ignore-path', empty, '--exit-code', '1', '--log-level', 'error'],
                input=text, capture_output=True, text=True, cwd=empty, env=env,
                timeout=SCAN_TIMEOUT_SECONDS, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ChangeError(f'the secret scan could not run ({error}); the run is refused') \
                from None
    if result.returncode == 1:
        raise ChangeError('gitleaks found a possible secret in the text to be sent; the run is '
                          'refused and nothing was sent')
    if result.returncode != 0:
        raise ChangeError(f'the secret scan failed (exit {result.returncode}); the run is refused')
