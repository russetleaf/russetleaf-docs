#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Shared helpers for the rl-cross-review tests: temporary Git repositories, policies and stubs.

Everything is created in temporary folders; no provider, network or GitHub call is made, and
the real home (the installed policy, the output folder) is never read or written.
"""
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'rl_cross_review'
SOURCE_PROMPTS = TOOLS / 'rl_cross_review' / 'prompts'
PATHS_LIST = '/.github/\n/tools/\n/scripts/workstation/\n'
# Git with no user or system configuration, so no signing key or hook of the operator's is used.
GIT_ENV = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
           'GIT_AUTHOR_NAME': 'Test', 'GIT_AUTHOR_EMAIL': 'test@example.invalid',
           'GIT_COMMITTER_NAME': 'Test', 'GIT_COMMITTER_EMAIL': 'test@example.invalid'}


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True,
                          text=True, env=GIT_ENV, stdin=subprocess.DEVNULL).stdout.strip()


def write_files(repo, files):
    for name, text in files.items():
        path = Path(repo) / name
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')


ORIGIN = 'git@github.com:russetleaf/russetleaf-docs.git'


def make_repo(folder, base_files, head_files, origin=ORIGIN, paths_list=PATHS_LIST,
              renames=(), main=True):
    """Create a repository with a base commit and a head commit; return (repo, base, head).
    With `main`, `origin/main` points at the base commit, as after a fetch."""
    repo = Path(folder) / 'clone'
    repo.mkdir()
    git(repo, 'init', '-q', '-b', 'main')
    files = dict(base_files)
    if paths_list is not None:
        files['.github/merge-gate-paths.txt'] = paths_list
    write_files(repo, files)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '--no-gpg-sign', '-m', 'base')
    base = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'switch', '-q', '-c', 'change')
    for old, new in renames:
        (repo / new).parent.mkdir(parents=True, exist_ok=True)
        git(repo, 'mv', old, new)
    write_files(repo, head_files)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '--no-gpg-sign', '-m', 'head')
    head = git(repo, 'rev-parse', 'HEAD')
    git(repo, 'remote', 'add', 'origin', origin)
    if main:
        git(repo, 'update-ref', 'refs/remotes/origin/main', base)
    return repo, base, head


POLICY = """tier = "{tier}"
owner = "russetleaf"
repositories = ["russetleaf-docs", "russetleaf-gitops", "russetleaf-infra", "russetleaf-wordpress"]
provider = "codex"
fallback = {fallback}

[providers.codex]
adapter = "codex"
vendor = "openai"
model = "gpt-6.2-sol"
model_family = "openai"
evaluation = "{evaluation}"
codex_home = "{codex_home}"
read_reach_checked = "{read_reach_checked}"
key_attributes = ["service", "rl-cross-review", "kind", "openai-api-key"]

[providers.local]
adapter = "http"
vendor = "local"
model = "{local_model}"
model_family = "open-weight"
evaluation = "docs/security/ai-provider-evaluation.md"
base_url = "http://127.0.0.1:8080/v1"
max_diff_bytes = {max_diff_bytes}

[providers.claude]
adapter = "http"
vendor = "anthropic"
model = "claude-test"
model_family = "anthropic"
evaluation = "docs/security/ai-provider-evaluation.md"
base_url = "https://api.example.invalid/v1"
"""


def write_policy(folder, tier='standard', fallback='["local"]', evaluation='record.md',
                 codex_home=None, local_model='open-model-1', max_diff_bytes=60000,
                 read_reach_checked='spec record'):
    """Write a test policy in `folder` and return its path; `codex_home` is created."""
    folder = Path(folder)
    home = Path(codex_home) if codex_home else folder / 'codex-home'
    home.mkdir(parents=True, exist_ok=True)
    path = folder / 'policy.toml'
    path.write_text(POLICY.format(tier=tier, fallback=fallback, evaluation=evaluation,
                                  codex_home=home, local_model=local_model,
                                  max_diff_bytes=max_diff_bytes,
                                  read_reach_checked=read_reach_checked), encoding='utf-8')
    return path


class Completed:
    def __init__(self, stdout='', stderr='', returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, returncode


# The key a `secret-tool lookup` answers with in the tests.
TEST_KEY = 'sk-test'
KEY_ATTRIBUTES = ['service', 'rl-cross-review', 'kind', 'openai-api-key']


class Recorder:
    """A stand-in for subprocess.run that records each call and answers from a fixture; a
    `secret-tool lookup` is answered with `key` (TEST_KEY by default; None answers as a missing
    item) and recorded in `key_calls` instead."""

    def __init__(self, stdout='', stderr='', returncode=0, fixture=None, key=TEST_KEY):
        if fixture is not None:
            stdout = (FIXTURES / fixture).read_text(encoding='utf-8')
        self.answer = Completed(stdout, stderr, returncode)
        self.calls = []
        self.key_calls = []
        self.key = key

    def __call__(self, argv, **kwargs):
        if list(argv[:2]) == ['secret-tool', 'lookup']:
            self.key_calls.append((list(argv), kwargs))
            return Completed(self.key + '\n') if self.key else Completed('', '', 1)
        self.calls.append((list(argv), kwargs))
        return self.answer


# A stand-in for xdg-dbus-proxy: it records its arguments next to itself, writes its ready byte
# to its --fd, and stops when that pipe is closed, as the manual page says the real one does.
FAKE_PROXY = """#!{python}
import os, select, sys
from pathlib import Path
Path(sys.argv[0]).with_suffix('.args').write_text('\\n'.join(sys.argv[1:]))
fd = int(next(arg for arg in sys.argv if arg.startswith('--fd='))[5:])
os.write(fd, b'x')
poller = select.poll()
poller.register(fd, 0)
poller.poll()
"""


def codex_installed_at(test, path):
    """Point the codex adapter's root-owned binary check (decision 20) at a stand-in owned by the
    user running the tests, for the rest of `test`."""
    from rl_cross_review.adapters import codex
    patcher = mock.patch.multiple(codex, CODEX_PATH=str(path), ROOT_UID=os.getuid())
    patcher.start()
    test.addCleanup(patcher.stop)


def fake_programs(folder, environ, names=('codex', 'bwrap'), proxy=True):
    """Write never-run stand-ins for the programs the codex adapter looks up on the PATH, and a
    working stand-in for xdg-dbus-proxy, and return `environ` with the PATH set to their folder
    and a session bus socket path."""
    folder.mkdir()
    for name in names:
        path = folder / name
        path.write_text('#!/bin/sh\nexit 99\n')
        path.chmod(0o755)
    if proxy:
        path = folder / 'xdg-dbus-proxy'
        path.write_text(FAKE_PROXY.format(python=sys.executable))
        path.chmod(0o755)
    return dict(environ, PATH=str(folder),
                DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/1000/bus')


def no_scan(text):
    """A secret scan that finds nothing, for tests that do not test the scan."""
    return None
