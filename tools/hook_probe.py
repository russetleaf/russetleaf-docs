#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Probe the guard hook's decisions offline, on sample tool calls read from a file.

The tool reads sample tool calls from a file and reports what the guard hook
(tools/claude_guard_hook.py) would decide for each, without the live hook judging them,
since they never appear on a live command line. With the hook's unit tests in tools/tests/,
it is the sanctioned way to test the hook's decisions; AGENTS.md ("Never route around a
refusal") forbids testing them by typing or disguising a command on a live command line
(brief 286, answered E, decision log 2026-12-30). Run it on a samples file:

    python3 tools/hook_probe.py <samples-file>

The file is JSON (a list of samples, or an object with a "samples" list) or JSONL (one
sample per line; blank lines and lines starting with # are skipped). Each sample is an
object with:
  - tool_name (required): the tool, such as "Bash", "Read" or "Write";
  - tool_input (required): the tool's input, such as {"command": "..."} for Bash;
  - name (optional): a label printed with the result;
  - cwd (optional): the session folder, passed to the hook as its input's "cwd";
  - environment (optional): an object of environment variables set while the sample is
    judged and restored afterwards, such as {"HOME": "/tmp/probe-home"}, which the file
    tools' checks use to find the home folder;
  - pr_body (optional): the body the stubbed `gh pr view` returns for a `gh pr merge`
    sample; when absent or null, the stub reports that the body cannot be read, so the
    merge check fails closed, as the live hook does when gh fails;
  - expect (optional marker): "allow" or "refuse"; a result that differs is marked
    MISMATCH and makes the exit status 1.

Each sample is passed in-process to claude_guard_hook.decide(), the same entry point the
live hook calls, and the result is printed as `allow` or `refuse: <reason>`. No sample is
ever executed: the hook only reads the text, and the one subprocess the hook can start, the
merge check's `gh pr view`, is replaced for the run by a stub that returns `pr_body` and
starts nothing.

Exit status: 0 when every sample was judged and matched its `expect` marker (if any); 1
when any sample did not match; 2 when the file cannot be read or a sample is malformed.
"""
import argparse
import contextlib
import functools
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_guard_hook  # noqa: E402

EXPECTATIONS = ('allow', 'refuse')


class SampleError(ValueError):
    """A samples file or a sample that cannot be read."""


class StubGh:
    """Stands in for subprocess.run in the merge check: returns a body and starts nothing."""

    def __init__(self, body):
        self.body = body
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append(list(args))
        if not isinstance(self.body, str):
            return subprocess.CompletedProcess(args, 1, stdout='', stderr='stub: no pull request body')
        return subprocess.CompletedProcess(args, 0, stdout=json.dumps({'body': self.body}), stderr='')


def load_samples(text):
    """Return the list of samples in a JSON or JSONL text."""
    try:
        data = json.loads(text)
    except ValueError:
        data = None
        samples = []
        for number, line in enumerate(text.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            try:
                samples.append(json.loads(line))
            except ValueError as error:
                raise SampleError(f'line {number} is not JSON: {error}') from None
    else:
        if isinstance(data, dict) and 'tool_name' in data:
            samples = [data]
        elif isinstance(data, dict):
            samples = data.get('samples')
        else:
            samples = data
    if not isinstance(samples, list):
        raise SampleError('the file holds no list of samples')
    for index, sample in enumerate(samples, 1):
        validate(sample, index)
    return samples


def validate(sample, index):
    """Raise SampleError if a sample lacks its required fields or has a malformed one."""
    if not isinstance(sample, dict):
        raise SampleError(f'sample {index} is not an object')
    if not isinstance(sample.get('tool_name'), str) or not sample['tool_name']:
        raise SampleError(f'sample {index} has no tool_name')
    if 'tool_input' not in sample:
        raise SampleError(f'sample {index} has no tool_input')
    environment = sample.get('environment', {})
    if not isinstance(environment, dict) or not all(
            isinstance(key, str) and isinstance(value, str) for key, value in environment.items()):
        raise SampleError(f'sample {index} has an environment that is not an object of strings')
    if sample.get('expect') not in (None,) + EXPECTATIONS:
        raise SampleError(f'sample {index} has an expect other than "allow" or "refuse"')
    if sample.get('pr_body') is not None and not isinstance(sample['pr_body'], str):
        raise SampleError(f'sample {index} has a pr_body that is not a string')


@contextlib.contextmanager
def environment_set(variables):
    """Set environment variables for the duration of the block, then restore them."""
    saved = {key: os.environ.get(key) for key in variables}
    os.environ.update(variables)
    try:
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@contextlib.contextmanager
def merge_check_stubbed(gh):
    """Make the hook's merge check use the stub instead of starting `gh pr view`."""
    original = claude_guard_hook.merge_refusal
    claude_guard_hook.merge_refusal = functools.partial(original, run=gh)
    try:
        yield
    finally:
        claude_guard_hook.merge_refusal = original


def judge(sample):
    """Return the hook's reason for refusing a sample, or None if it is allowed."""
    event = {'tool_name': sample['tool_name'], 'tool_input': sample['tool_input']}
    if 'cwd' in sample:
        event['cwd'] = sample['cwd']
    with environment_set(sample.get('environment', {})), \
            merge_check_stubbed(StubGh(sample.get('pr_body'))):
        return claude_guard_hook.decide(event)


def probe(samples, out=None):
    """Judge every sample, print each result, and return the number of mismatches."""
    out = out or sys.stdout
    mismatches = 0
    for index, sample in enumerate(samples, 1):
        reason = judge(sample)
        verdict = 'refuse' if reason else 'allow'
        label = f"{index} {sample['name']}" if sample.get('name') else str(index)
        line = f'{label}: {verdict}' + (f': {reason}' if reason else '')
        expected = sample.get('expect')
        if expected and expected != verdict:
            mismatches += 1
            line += f' [MISMATCH: expected {expected}]'
        print(line, file=out)
    return mismatches


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('samples', help='a JSON or JSONL file of sample tool calls')
    args = parser.parse_args(argv)
    try:
        samples = load_samples(Path(args.samples).read_text(encoding='utf-8'))
    except (OSError, UnicodeDecodeError, SampleError) as error:
        print(f'hook_probe: {error}', file=sys.stderr)
        return 2
    return 1 if probe(samples) else 0


if __name__ == '__main__':
    sys.exit(main())
