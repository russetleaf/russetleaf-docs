# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_open_items_hook.py: which replies it sends back."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

# The hook reads usage.json from the state directory; the tests never read the real one.
STATE_HOME = tempfile.mkdtemp()
os.environ['XDG_STATE_HOME'] = STATE_HOME
# Run from rl-console's pane 1, the tests would inherit its variables; each test sets its own.
os.environ.pop('RL_CONSOLE', None)
os.environ.pop('RL_CONSOLE_TEST', None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_open_items_hook as hook  # noqa: E402

# The waiting-approvals lookup runs rl-agent-gh in the clones under CLONE_ROOT; the tests never
# reach the real clones or GitHub: an empty folder holds no clone, so nothing is run.
NO_CLONES = tempfile.mkdtemp()
hook.CLONE_ROOT = NO_CLONES

# The budget review's due state depends on the date; the other tests run as if none were due,
# and BudgetReviewTest restores the real check with fixed dates.
REAL_BUDGET_REVIEW_DUE = hook.budget_review_due
hook.budget_review_due = lambda now: None

HOOK = Path(__file__).resolve().parents[1] / 'claude_open_items_hook.py'
FULL = '- Full list: `~/.local/state/russetleaf/open-items.md`'
PACE = '- Pace: five-hour 50% at 60% elapsed, seven-day 40% at 50% elapsed; none started.\n'


def entry(kind, content):
    return json.dumps({'type': kind, 'message': {'role': kind, 'content': content}})


def transcript(lines):
    f = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False, encoding='utf-8')
    f.write('\n'.join(lines) + '\n')
    f.close()
    return f.name


# Wake sources, in the formats Claude Code records (samples from session transcripts of
# 2026-12-29 and 2026-12-30).
def iso(seconds):
    """Unix seconds as a transcript timestamp."""
    return time.strftime('%Y-%m-%dT%H:%M:%S.000Z', time.gmtime(seconds))


def stamped(kind, content, when=None, result=None):
    data = {'type': kind, 'message': {'role': kind, 'content': content}}
    if when is not None:
        data['timestamp'] = iso(when)
    if result is not None:
        data['toolUseResult'] = result
    return json.dumps(data)


def tool_call(call_id, name, args, when=None):
    return stamped('assistant', [{'type': 'tool_use', 'id': call_id, 'name': name, 'input': args}], when)


def tool_result(call_id, text, when=None, result=None, error=False):
    block = {'type': 'tool_result', 'tool_use_id': call_id, 'content': text}
    if error:
        block['is_error'] = True
    return stamped('user', [block], when, result)


def cron_create(cron, job='2f76259b', recurring=False, when=None, prompt='Pace check: resume', next_fire=None):
    """A CronCreate call and its result; next_fire (Unix seconds) goes in toolUseResult."""
    args = {'cron': cron, 'prompt': prompt}
    if not recurring:
        args['recurring'] = False
    kind = 'recurring job' if recurring else 'one-shot task'
    text = (f'Scheduled {kind} {job} ({cron}). Next run: soon. Session-only (not written to disk, dies '
            'when Claude exits). ' + ('Auto-expires after 30 days.' if recurring else
                                      'It will fire once then auto-delete.'))
    result = None
    if next_fire is not None:
        result = {'id': job, 'humanSchedule': cron, 'recurring': recurring, 'durable': False,
                  'nextFireAt': next_fire * 1000}
    return [tool_call('c' + job, 'CronCreate', args, when), tool_result('c' + job, text, when, result)]


def cron_delete(job='2f76259b'):
    return [tool_call('d' + job, 'CronDelete', {'id': job}),
            tool_result('d' + job, f'Cancelled job {job}.', result={'id': job})]


def wakeup(delay, when, stop=False, call_id='w1'):
    args = {'delaySeconds': delay, 'reason': 'pace'}
    if stop:
        args['stop'] = True
    return [tool_call(call_id, 'ScheduleWakeup', args, when), tool_result(call_id, 'Wakeup scheduled.', when)]


def shell_launch(task='bl0bjrrw5'):
    return [tool_call('s' + task, 'Bash', {'command': 'sleep 600', 'run_in_background': True}),
            tool_result('s' + task, f'Command running in background with ID: {task}. Output is being '
                        f'written to: /tmp/tasks/{task}.output. You will be notified when it completes.',
                        result={'backgroundTaskId': task})]


def monitor_start(task='blvot0kc5', when=None, timeout_ms=300000, persistent=False, details=True):
    """A Monitor call and its result, as recorded on 2026-11-28."""
    text = (f'Monitor started (task {task}, expires in 5m unless the source ends first; you get one notice '
            'at expiry \u2014 re-arm if you still need the watch). You will be notified on each event.')
    result = {'taskId': task, 'timeoutMs': timeout_ms, 'persistent': persistent} if details else None
    return [tool_call('m' + task, 'Monitor', {'command': 'until false; do sleep 15; done',
                                              'description': 'Wait for CI'}, when),
            tool_result('m' + task, text, when, result)]


def monitor_expired(task='blvot0kc5', queued=False):
    text = (f'<task-notification>\n<task-id>{task}</task-id>\n<summary>Monitor event: "Wait for CI"</summary>\n'
            '<event>[Monitor expired after 5m with no events delivered. Re-arm it if you still need the '
            'watch.]</event>\n</task-notification>')
    if queued:
        return json.dumps({'type': 'queue-operation', 'operation': 'remove', 'content': text})
    return json.dumps({'type': 'user', 'origin': {'kind': 'task-notification'}, 'message': {'role': 'user',
                                                                                         'content': text}})


def shell_note(task='bl0bjrrw5', status='completed'):
    return json.dumps({'type': 'user', 'origin': {'kind': 'task-notification'}, 'turnOrigin': 'task_notification',
                       'message': {'role': 'user', 'content': f'<task-notification>\n<task-id>{task}</task-id>\n'
                                   f'<status>{status}</status>\n<summary>Background command done</summary>\n'
                                   '</task-notification>'}})


# A background shell command still running: a wake source, for transcripts whose test is about
# something else.
WAKE = shell_launch('bwake0001')

# The block's reason is one short line per problem; the full text goes to hook-reason.md
# (quiet-interface decision 1, B, 2026-12-31). Most tests check the full text, so decide() gives
# it as the reason, and the short lines as 'short'.
REASON_PATH = Path(STATE_HOME) / 'russetleaf' / 'hook-reason.md'


def decide(data, now=None):
    """hook.decide(), with the full text the hook wrote to hook-reason.md as the reason."""
    REASON_PATH.unlink(missing_ok=True)
    result = hook.decide(data, now)
    if result and 'reason' in result:
        text = REASON_PATH.read_text(encoding='utf-8')
        result = dict(result, short=result['reason'], reason=text.split('\n\n', 1)[1].rstrip('\n'))
    return result


class HeadingTest(unittest.TestCase):
    def test_headings_accepted(self):
        for text in ['Done.\n\n## Open items\n\n- push', 'Done.\n\n**Open items:** none',
                     'Done.\n\nOpen items: None', 'x\n### open items\n- a']:
            self.assertTrue(hook.has_open_items(text), text)

    def test_missing_or_early_heading_refused(self):
        self.assertFalse(hook.has_open_items('Done. Reply: next'))
        self.assertFalse(hook.has_open_items('## Open items\n- a\n\n' + 'x' * 5000))
        self.assertFalse(hook.has_open_items('There are no open items mentioned in passing? no'))


class ActionItemsTest(unittest.TestCase):
    """One to three action items and the full list's file; no pointer elsewhere (2026-12-28)."""

    def section(self, items, full=FULL):
        return ('Done.\n\n## Open items\n\n' + items +
                '\n- Independent background work: 10 running\n' + PACE + '' + full + '\n\nReply: **next**')

    def test_one_to_three_items_accepted(self):
        for items in ['1. None', '1. Decision 5.6 decision 6 (unblocks 4 h).',
                      '1. Decision 5.6 decision 6.\n2. Decision 4.7 decision 11.\n3. Hand-off: step 4.3.']:
            self.assertIsNone(decide({'last_assistant_message': self.section(items)}), items)

    def test_nested_lines_do_not_count(self):
        items = '1. Decision 5.6 decision 6.\n    - unblocks the 5.6 build (6 h)\n    - and step 5.7'
        self.assertEqual(len(hook.action_items(self.section(items))), 1)
        self.assertIsNone(decide({'last_assistant_message': self.section(items)}))

    def test_four_items_refused(self):
        items = '\n'.join(f'{n}. item {n}' for n in range(1, 5))
        result = decide({'last_assistant_message': self.section(items)})
        self.assertIn('has 4 action items', result['reason'])

    def test_no_item_refused(self):
        reply = ('Done.\n\n## Open items\n\n- Independent background work: 10 running\n' + PACE + ''
                 + FULL + '\n')
        result = decide({'last_assistant_message': reply})
        self.assertIn('has 0 action items', result['reason'])

    def test_status_lines_are_not_items(self):
        items = '1. None\n- **Next batch:** the 6.3 prep build.\n- Waiting approvals: none'
        self.assertEqual(len(hook.action_items(self.section(items))), 1)

    def test_the_no_work_line_is_gone(self):
        # I1-161 as changed on 2027-01-02: the line is neither a status line nor a trailer.
        self.assertEqual(len(hook.action_items(self.section('1. None\n- No background work available: x'))), 2)
        self.assertIsNone(hook.one_line(ONE + '\n- No background work available: x\n'))

    def test_full_list_line_required(self):
        result = decide({'last_assistant_message': self.section('1. None', full='')})
        self.assertEqual(result['reason'], hook.FULL_LIST_REASON)

    def test_full_list_as_plain_line_or_link_accepted(self):
        for full in ['Full list: `~/.local/state/russetleaf/open-items.md`',
                     '- Full list: [open-items.md](https://github.com/russetleaf/russetleaf-agent-state'
                     '/blob/main/open-items.md)']:
            self.assertIsNone(decide({'last_assistant_message': self.section('1. None', full)}), full)

    def test_pointer_to_the_file_allowed(self):
        full = '- The rest: see the full list in `~/.local/state/russetleaf/open-items.md`.'
        self.assertIsNone(decide({'last_assistant_message': self.section('1. None', full)}))

    def test_pointers_to_another_reply_refused(self):
        for pointer in ['1. The rest, as in my earlier reply.',
                        '1. Everything else: see the full list above.',
                        '1. The remaining items, as listed in my 5.6 reply.']:
            result = decide({'last_assistant_message': self.section(pointer)})
            self.assertIsNotNone(result, pointer)
            self.assertIn('only pointer allowed', result['reason'], pointer)

    def test_status_file_pointer_on_the_background_line_allowed(self):
        reply = ('Done.\n\n## Open items\n\n1. None\n- Independent background work: '
                 '10 running (see `~/.local/state/russetleaf/agents-status.md`)\n' + PACE + FULL + '\n')
        self.assertIsNone(decide({'last_assistant_message': reply}))

    def test_no_decisions_section_needed(self):
        self.assertIsNone(decide({'last_assistant_message': self.section('1. Hand-off: step 4.3.')}))


class BackgroundLineTest(unittest.TestCase):
    def test_line_required_in_open_items(self):
        reply = 'Done.\n\n## Open items\n\n- push'
        self.assertEqual(decide({'last_assistant_message': reply})['reason'],
                         hook.BACKGROUND_REASON)
        self.assertIsNone(decide(
            {'last_assistant_message': reply + '\n- Independent background work: 10 running\n' + PACE + '' + FULL}))

    def test_line_before_open_items_does_not_count(self):
        reply = 'Independent background work: 10 running\n\n## Open items\n\nNone'
        self.assertFalse(hook.has_background_line(reply))

    def test_missing_list_reports_only_the_list(self):
        self.assertTrue(decide({'last_assistant_message': 'Done.'})['reason'].startswith(hook.REASON))


class DecisionsHeadingTest(unittest.TestCase):
    def test_decisions_heading_is_not_a_brief(self):
        reply = 'x\n\n## Open items\n\n- **Decisions:** None\n- Independent background work: 10 running'
        self.assertEqual(hook.decision_problems(reply), [])


class DecideTest(unittest.TestCase):
    def test_last_assistant_message_used(self):
        self.assertEqual(decide({'last_assistant_message': 'Reply: next'})['decision'], 'block')
        self.assertIsNone(decide({'last_assistant_message': 'x\n\n## Open items\n\n1. None\n- Independent background work: 10 running\n' + PACE + '' + FULL}))

    def test_never_blocks_twice(self):
        self.assertIsNone(decide({'stop_hook_active': True, 'last_assistant_message': 'x'}))

    def test_reply_read_from_transcript_after_last_prompt(self):
        path = transcript(TEN + [
            entry('user', 'first prompt'),
            entry('assistant', [{'type': 'text', 'text': 'old\n\n## Open items\n\nNone'}]),
            entry('user', [{'type': 'text', 'text': 'second prompt'}]),
            entry('assistant', [{'type': 'text', 'text': 'Working on it.'}]),
            entry('assistant', [{'type': 'tool_use', 'id': 't', 'name': 'Bash', 'input': {}}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': 'ok'}]),
            entry('assistant', [{'type': 'text', 'text': 'Done. Reply: next'}]),
        ])
        self.assertEqual(decide({'transcript_path': path})['decision'], 'block')
        path = transcript(TEN + [
            entry('user', 'prompt'),
            entry('assistant', [{'type': 'text', 'text': 'Done.\n\n## Open items\n\n- push\n- Independent background work: 10 running\n' + PACE + '' + FULL}]),
        ])
        self.assertIsNone(decide({'transcript_path': path}))

    def test_unreadable_reply_lets_stop_through(self):
        self.assertIsNone(decide({'transcript_path': '/nonexistent/t.jsonl'}))
        self.assertIsNone(decide({}))


END = '\n\n## Open items\n\n1. None\n- Independent background work: 10 running\n' + PACE + '' + FULL + '\n\nReply: **next**'
LOG = '2>&1 | tee ~/.local/state/russetleaf/handoff/step-2.log'
SSH_TEXT = '{ git log --oneline -1; } ' + LOG + '\nssh -T git@github.com'
SSH_BLOCK = '```bash\n' + SSH_TEXT + '\n```'
STEP_TEXT = '{ tofu plan; } ' + LOG
STEP_BLOCK = '**Step 2. Plan.**\n\n```bash\n' + STEP_TEXT + '\n```\n\nExpected: no changes.'
OTHER = json.dumps({'command': 'git status'})
# The reply that passed on 2026-12-29: one command, no Step label, not copied, not logged.
MERGE = 'Merge it now:\n\n```bash\ngh pr merge 497 --squash --admin\n```'
SCRATCH = '/tmp/rl-scratch/step-2.sh'


def write(text, path=SCRATCH):
    return json.dumps({'file_path': path, 'content': text + '\n'})


def bash(command):
    return json.dumps({'command': command})


def copy(text, path=SCRATCH):
    """The turn's calls that write text to a file, copy it and check the clipboard."""
    return [write(text, path), bash(f'timeout 10 wl-copy -n < {path} >/dev/null 2>&1; '
                                    f'wl-paste -n | cmp -s - {path} && echo copied')]


class HandoffTest(unittest.TestCase):
    def test_ssh_in_prose_refused(self):
        problems = hook.handoff_problems('Run `ssh -T git@github.com` first.' + END, [])
        self.assertEqual(problems, [hook.SSH_REASON])

    def test_ssh_as_last_line_of_copied_block_accepted(self):
        reply = 'Push needs the connection.\n\n' + SSH_BLOCK + '\n\nIt prints `ssh -T git@github.com`.' + END
        self.assertEqual(hook.handoff_problems(reply, copy(SSH_TEXT)), [])

    def test_ssh_not_last_line_refused(self):
        reply = '```bash\nssh -T git@github.com\ngit push\n```\n\nThen `ssh -T git@github.com`.' + END
        self.assertIn(hook.SSH_REASON, hook.handoff_problems(reply, []))

    def test_step_or_ssh_block_without_wl_copy_refused(self):
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, [OTHER]), [hook.COPY_REASON])
        self.assertEqual(hook.handoff_problems(SSH_BLOCK + END, []), [hook.COPY_REASON])
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, copy(STEP_TEXT)), [])

    def test_copy_check_skipped_without_transcript(self):
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, None), [])

    def test_blocks_labelled_as_agents_md_names_are_not_to_be_run(self):
        for block in ['Example:\n\n```bash\npython3 tools/x.py\n```',
                      'Output:\n\n```sh\nok\n```',
                      '**Expected:**\n\n```bash\nNo changes.\n```',
                      '- Example:\n\n```bash\nls\n```',
                      'The old command (not to be run):\n\n```bash\ngh pr merge 1 --admin\n```',
                      'The hook runs:\n\n```text\npython3 tools/x.py\n```',
                      'The hook:\n\n```python\nprint(1)\n```']:
            reply = block + '\n\n## Open items\n\nNone'
            self.assertEqual(hook.handoff_problems(reply, []), [], block)

    def test_other_labels_do_not_exempt(self):
        for block in ['For example, the hook runs:\n\n```bash\ngh pr merge 1\n```',
                      'Expected: no changes, then run:\n\n```bash\ngh pr merge 1\n```',
                      'The output of this goes to the log:\n\n```bash\ngh pr merge 1\n```',
                      'Sample:\n\n```bash\ngh pr merge 1\n```',
                      '```bash\n# example\ngh pr merge 1 --admin\n```',
                      'Do not run the old one; run:\n\n```bash\ngh pr merge 1\n```']:
            problems = hook.handoff_problems(block + END, [])
            self.assertEqual(len(problems), 2, block)
            self.assertEqual(problems[0], hook.COPY_REASON)


class FenceTest(unittest.TestCase):
    """Blockquoted, ~~~ and untagged fenced blocks are blocks to be run (2026-12-29)."""

    def test_hidden_blocks_found(self):
        for reply in ['> Run:\n>\n> ```bash\n> gh pr merge 1 --admin\n> ```',
                      'Run:\n\n~~~bash\ngh pr merge 1 --admin\n~~~',
                      'Run:\n\n```\ngh pr merge 1 --admin\n```',
                      'Run:\n\n````sh\ngh pr merge 1 --admin\n````',
                      '1. Run:\n\n    ```bash\n    gh pr merge 1 --admin\n    ```',
                      'Run:\n\n```console\ngh pr merge 1 --admin\n```',
                      'Run:\n\n```zsh\ngh pr merge 1 --admin\n```',
                      'Run:\n\n```shell-session\ngh pr merge 1 --admin\n```',
                      'Run:\n\n<pre>gh pr merge 1 --admin</pre>',
                      'Run:\n\n<pre><code>\ngh pr merge 1 --admin\n</code></pre>',
                      '> Run:\n>\n> <PRE class="x">\n> gh pr merge 1 --admin\n> </PRE>']:
            self.assertEqual(hook.runnable_blocks(reply), [('gh pr merge 1 --admin', ['gh pr merge 1 --admin'])],
                             reply)
            problems = hook.handoff_problems(reply + END, [])
            self.assertEqual(problems[0], hook.COPY_REASON, reply)
            self.assertIn('`gh pr merge 1 --admin`', problems[1], reply)

    def test_blockquoted_block_copied_and_wrapped_accepted(self):
        reply = '> Run:\n>\n> ```bash\n> ' + STEP_TEXT + '\n> ```' + END
        self.assertEqual(hook.handoff_problems(reply, copy(STEP_TEXT)), [])

    def test_ssh_inside_a_tilde_block_is_not_prose(self):
        reply = '~~~bash\n' + SSH_TEXT + '\n~~~' + END
        self.assertEqual(hook.handoff_problems(reply, copy(SSH_TEXT)), [])


class ClipboardTest(unittest.TestCase):
    """(a) Any shell block to be run, Step label or not, needs wl-copy then a wl-paste | cmp
    check in the turn (decision log, 2026-12-29)."""

    def test_one_command_block_without_a_step_needs_the_copy(self):
        text = '{ gh pr merge 497 --squash; } ' + LOG
        reply = MERGE.replace('gh pr merge 497 --squash --admin', text)
        self.assertEqual(hook.handoff_problems(reply + END, [OTHER]), [hook.COPY_REASON])
        self.assertEqual(hook.handoff_problems(reply + END, copy(text)), [])

    def test_wl_copy_without_the_cmp_check_refused(self):
        for calls in [[write(STEP_TEXT), bash('printf x | timeout 10 wl-copy')],
                      [write(STEP_TEXT), bash(f'wl-copy -n < {SCRATCH} >/dev/null 2>&1')]]:
            self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_copy_of_another_text_refused(self):
        calls = copy('{ git status; } ' + LOG)
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_copy_of_a_file_the_turn_did_not_write_refused(self):
        calls = [bash(f'wl-copy -n < {SCRATCH} >/dev/null 2>&1; wl-paste -n | cmp -s - {SCRATCH}')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_check_against_another_file_refused(self):
        calls = [write(STEP_TEXT), write(STEP_TEXT, '/tmp/rl-scratch/other.sh'),
                 bash(f'wl-copy -n < {SCRATCH} >/dev/null 2>&1; '
                      'wl-paste -n | cmp -s - /tmp/rl-scratch/other.sh')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_file_changed_between_copy_and_check_refused(self):
        calls = [write(STEP_TEXT), bash(f'wl-copy -n < {SCRATCH} >/dev/null 2>&1'),
                 write('other'), bash(f'wl-paste -n | cmp -s - {SCRATCH}')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_file_overwritten_by_a_redirect_or_edit_refused(self):
        for change in [bash(f'echo other > {SCRATCH}'),
                       json.dumps({'file_path': SCRATCH, 'old_string': 'plan', 'new_string': 'apply'})]:
            calls = [write(STEP_TEXT), change] + copy(STEP_TEXT)[1:]
            self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_check_before_the_last_copy_refused(self):
        calls = copy(STEP_TEXT) + [write('other', '/tmp/rl-scratch/b.sh'),
                                   bash('wl-copy -n < /tmp/rl-scratch/b.sh >/dev/null 2>&1')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON])

    def test_check_in_a_later_call_accepted(self):
        calls = [write(STEP_TEXT), bash(f'timeout 10 wl-copy -n < {SCRATCH} >/dev/null 2>&1'), OTHER,
                 bash(f'wl-paste -n | cmp -s - {SCRATCH} && echo copied')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [])

    def test_heredoc_write_accepted(self):
        calls = [bash(f"mkdir -p /tmp/rl-scratch\ncat > {SCRATCH} <<'EOF'\n{STEP_TEXT}\nEOF\n"
                      f'wl-copy -n < {SCRATCH} >/dev/null 2>&1\nwl-paste -n | cmp -s - {SCRATCH} && echo ok')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [])

    def test_relative_path_matches_the_written_file(self):
        calls = [write(STEP_TEXT), bash('cd /tmp/rl-scratch && wl-copy -n < step-2.sh >/dev/null 2>&1 '
                                        '&& wl-paste -n | cmp -s - step-2.sh && echo copied')]
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [])

    def test_check_not_in_the_plain_form_refused(self):
        for check in [f'wl-paste -n | cmp -s - {SCRATCH} && echo ok || echo ok',
                      f'wl-paste -n | cmp -s - {SCRATCH} || true',
                      f'wl-paste -n | cmp -s - {SCRATCH}',
                      f'! wl-paste -n | cmp -s - {SCRATCH} && echo ok',
                      f'wl-paste | cmp -s - {SCRATCH} && echo ok',
                      f'wl-paste -n | cmp - {SCRATCH} && echo ok',
                      f'wl-paste -n | cmp -s {SCRATCH} - && echo ok',
                      f'wl-paste -n | cmp -s - {SCRATCH} ; echo ok',
                      f'if wl-paste -n | cmp -s - {SCRATCH}; then echo ok; fi']:
            calls = [write(STEP_TEXT), bash(f'wl-copy -n < {SCRATCH} >/dev/null 2>&1'), bash(check)]
            self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON], check)

    def test_wl_copy_in_quotes_a_grep_or_a_file_does_not_count(self):
        for calls in [
                [write(STEP_TEXT), bash(f'grep -n wl-copy tools/x.py; wl-paste -n | cmp -s - {SCRATCH}')],
                [write(STEP_TEXT), bash(f'echo "x; wl-copy -n < {SCRATCH}"; wl-paste -n | cmp -s - {SCRATCH}')],
                [write(STEP_TEXT), bash(f"grep 'wl-copy -n < {SCRATCH}' f; wl-paste -n | cmp -s - {SCRATCH}")],
                [write(STEP_TEXT), json.dumps({'file_path': '/tmp/x.md', 'content':
                                               f'wl-copy -n < {SCRATCH}; wl-paste -n | cmp -s - {SCRATCH}'})],
                [write(STEP_TEXT), bash(f'wl-copy -n < {SCRATCH}; echo "wl-paste -n | cmp -s - {SCRATCH}"')]]:
            self.assertEqual(hook.handoff_problems(STEP_BLOCK + END, calls), [hook.COPY_REASON], calls)

    def test_one_of_several_listed_blocks_copied_accepted(self):
        second = '**Step 3. Apply.**\n\n```bash\n{ tofu apply; } ' + LOG + '\n```'
        self.assertEqual(hook.handoff_problems(STEP_BLOCK + '\n\n' + second + END, copy(STEP_TEXT)), [])

    def test_decide_refuses_the_reply_of_2026_12_29(self):
        path = transcript(TEN + [
            entry('user', 'merge it'),
            entry('assistant', [{'type': 'tool_use', 'id': 't', 'name': 'Bash',
                                 'input': {'command': 'gh pr checks 497'}}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': 'pass'}]),
            entry('assistant', [{'type': 'text', 'text': MERGE + END}]),
        ])
        reason = decide({'transcript_path': path})['reason']
        self.assertIn(hook.COPY_REASON, reason)
        self.assertIn('not wrapped as a whole in the logging wrapper: `gh pr merge 497 --squash --admin`', reason)


class WrapperTest(unittest.TestCase):
    """(b) A copied block that does not prompt is wrapped in the logging wrapper; a prompting
    command goes on its own, unlogged (decision log, 2026-12-29)."""

    def problems(self, body):
        return hook.handoff_problems('Run:\n\n```bash\n' + body + '\n```' + END, copy(body))

    def test_wrapped_blocks_accepted(self):
        for body in ['{ gh pr merge 497 --squash; } ' + LOG,
                     '{\n  git switch main\n  git pull --ff-only\n} ' + LOG,
                     '{ git fetch; git status; } 2>&1 | tee -a ~/.local/state/russetleaf/handoff/merge.log',
                     '{ git log -1; } ' + LOG + '\nssh -T git@github.com',
                     '# Check the branch first.\n{ git branch --show-current; } ' + LOG,
                     '{ if true; then { echo a; }; fi; } ' + LOG,
                     '{\n  cat > /tmp/x <<\'EOF\'\n}\nEOF\n  git status\n} ' + LOG,
                     '{ git push \\\n    origin main; } ' + LOG]:
            self.assertEqual(self.problems(body), [], body)

    def test_unwrapped_blocks_refused(self):
        for body in ['gh pr merge 497 --squash --admin',
                     'git switch main\ngit pull',
                     '{ git status; } | tee ~/.local/state/russetleaf/handoff/x.log',
                     '{ git status; } 2>&1 | tee /tmp/x.log',
                     '{ git status; } ' + LOG + '\ngit push',
                     'git status\nssh -T git@github.com',
                     # A stray command outside the wrapper, before, between or after.
                     'gh pr merge 1 --admin\n{ git status; } ' + LOG,
                     '{ git status; } 2>&1 | tee /tmp/x.log\ngh pr merge 1\n{ git log; } ' + LOG,
                     '{ git status; } ' + LOG + '\n{ git log; } ' + LOG,
                     '{ git status; } ' + LOG + '; gh pr merge 1',
                     '{ git status; } ' + LOG + ' && gh pr merge 1',
                     '{ git status; } ' + LOG + '\nssh -T git@github.com\ngit push',
                     'echo "{ x; } ' + LOG + '"',
                     '{ git status; }']:
            problems = self.problems(body)
            self.assertEqual(len(problems), 1, body)
            self.assertIn('not wrapped as a whole in the logging wrapper', problems[0])

    def test_prompting_command_alone_accepted(self):
        for body in ['sudo apt-get install -y wl-clipboard', 'ssh-add -K',
                     'export BW_SESSION="$(bw unlock --raw)"', 'bw unlock', 'bw login',
                     'passwd', 'read -r -s -p "Passphrase: " TF_VAR_x', 'ssh -T git@github.com']:
            self.assertEqual(self.problems(body), [], body)

    def test_prompting_command_not_alone_refused(self):
        for body in ['sudo apt-get update\ngit status',
                     'sudo apt-get update\nsudo apt-get upgrade -y',
                     'sudo apt-get update && gh pr merge 1 --admin',
                     'sudo true; gh pr merge 1 --admin',
                     'bw unlock | tee /tmp/x',
                     'export BW_SESSION="$(bw unlock --raw)"\nexport X=1',
                     'cd /tmp\nsudo rm -rf x']:
            problems = self.problems(body)
            self.assertEqual(len(problems), 1, body)
            self.assertIn('not wrapped', problems[0])

    def test_setting_block_accepted(self):
        for body in ['cd ~/GitHub/russetleaf-infra', 'export AWS_PROFILE=rl-org\nunset TF_LOG',
                     'export TF_VAR_x="a b"']:
            self.assertEqual(self.problems(body), [], body)

    def test_setter_running_a_command_refused(self):
        for body in ['export X="$(gh pr merge 1 --admin)"', 'export X=$(gh pr merge 1)',
                     'export X=`gh pr merge 1`', 'cd "$(git rev-parse --show-toplevel)"',
                     'export X=1 | gh pr merge 1', 'source ./merge.sh', '. ./merge.sh',
                     'cd /tmp\nsource ./merge.sh']:
            problems = self.problems(body)
            self.assertEqual(len(problems), 1, body)
            self.assertIn('not wrapped', problems[0], body)

    def test_setting_block_with_a_chain_refused(self):
        for body in ['cd ~/GitHub/russetleaf-docs && gh pr merge 1 --admin',
                     'cd /tmp; gh pr merge 1', 'export X=1 || gh pr merge 1',
                     'cd /tmp\ngh pr merge 1']:
            self.assertIn('not wrapped', self.problems(body)[0], body)

    def test_wrapper_checked_without_a_transcript(self):
        self.assertIn('not wrapped', hook.handoff_problems(MERGE + END, None)[0])

    def test_each_unwrapped_block_named(self):
        reply = ('```bash\n{ git status; } ' + LOG + '\n```\n\n```bash\ngit push\n```\n\n'
                 '```sh\ngh pr merge 1\n```' + END)
        problems = hook.handoff_problems(reply, copy('{ git status; } ' + LOG))
        self.assertEqual(len(problems), 1)
        self.assertIn('`git push`; `gh pr merge 1`', problems[0])


class StepTest(unittest.TestCase):
    def test_step_without_next_reply_refused(self):
        reply = STEP_BLOCK + '\n\n## Open items\n\nNone'
        self.assertEqual(hook.handoff_problems(reply, copy(STEP_TEXT)), [hook.NEXT_REASON])

    def test_step_with_only_clicks_needs_no_copy(self):
        reply = '**Step 1. Sign in.** Open the portal and sign in.' + END
        self.assertEqual(hook.handoff_problems(reply, []), [])

    def test_decide_reads_calls_from_transcript(self):
        path = transcript(TEN + [
            entry('user', 'next'),
            entry('assistant', [{'type': 'tool_use', 'id': 't', 'name': 'Bash',
                                 'input': {'command': 'git status'}}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': 'ok'}]),
            entry('assistant', [{'type': 'text', 'text': STEP_BLOCK + END}]),
        ])
        self.assertEqual(decide({'transcript_path': path})['reason'], hook.COPY_REASON)
        written, copied = (json.loads(c) for c in copy(STEP_TEXT))
        path = transcript(TEN + [
            entry('user', 'next'),
            entry('assistant', [{'type': 'tool_use', 'id': 'w', 'name': 'Write', 'input': written}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 'w', 'content': 'ok'}]),
            entry('assistant', [{'type': 'tool_use', 'id': 't', 'name': 'Bash', 'input': copied}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': 'copied'}]),
            entry('assistant', [{'type': 'text', 'text': STEP_BLOCK + END}]),
        ])
        self.assertIsNone(decide({'transcript_path': path}))

    def test_reasons_combined(self):
        reason = decide({'last_assistant_message': 'Run `ssh -T git@github.com`.'})['reason']
        self.assertIn(hook.REASON, reason)
        self.assertIn(hook.SSH_REASON, reason)


REC_PART = """
### Recommendation: A, manual sync

**Why:**

- A bad commit never applies itself, and the quoted page shows automated sync stops after a failure.

**Why not the others:**

- **B, automatic sync with self-heal:** a bad commit applies itself within minutes.
"""


GOOD_BRIEF = """**Decision 1 of 2: CoreDNS sync mode**

- **The problem:** DNS changes are risky.
- **The standard:** Argo CD says "Automated sync will not occur if the previous sync failed" (https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).
- **Options:**
    - **A (recommended): manual sync.** Cost: none.
    - **B: automatic sync with self-heal.** Cost: none.

### Recommendation: A, manual sync

**Why:**

- A bad commit never applies itself, and the quoted page shows automated sync stops after a failure.

**Why not the others:**

- **B, automatic sync with self-heal:** a bad commit applies itself within minutes.

## Open items

- Decisions: None
- Independent background work: 10 running
- Pace: five-hour 50% at 60% elapsed, seven-day 40% at 50% elapsed; none started.
- Full list: `~/.local/state/russetleaf/open-items.md`
"""


class DecisionTest(unittest.TestCase):
    def test_full_brief_accepted(self):
        self.assertEqual(hook.decision_problems(GOOD_BRIEF), [])

    def test_no_decision_no_check(self):
        self.assertEqual(hook.decision_problems('Done.\n\n- **Decisions waiting:** 4a\n'), [])

    def test_missing_quote_and_url_refused(self):
        text = GOOD_BRIEF.replace('"Automated sync will not occur if the previous sync failed" '
                                  '(https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)',
                                  'common practice')
        problems = hook.decision_problems(text)
        self.assertEqual(len(problems), 1)
        self.assertIn('quoted word for word with its URL', problems[0])

    def test_url_without_quote_refused(self):
        text = GOOD_BRIEF.replace('"Automated sync will not occur if the previous sync failed"', 'it')
        self.assertIn('quoted word for word', hook.decision_problems(text)[0])

    def test_blockquote_counts_as_quote(self):
        text = GOOD_BRIEF.replace('Argo CD says "Automated sync will not occur if the previous sync failed"',
                                  'Argo CD:\n\n> Automated sync will not occur if the previous sync failed\n\n')
        self.assertEqual(hook.decision_problems(text), [])

    def test_single_option_refused(self):
        text = GOOD_BRIEF.replace('    - **B: automatic sync with self-heal.** Cost: none.\n', '')
        self.assertIn('options A and B', hook.decision_problems(text)[0])

    def test_missing_recommendation_refused(self):
        text = GOOD_BRIEF.replace(REC_PART, '')
        self.assertIn('"Recommendation: <letter>', hook.decision_problems(text)[0])

    def test_quote_in_open_items_does_not_count(self):
        text = GOOD_BRIEF.replace(
            '- **The standard:** Argo CD says "Automated sync will not occur if the previous sync failed" '
            '(https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).\n', '')
        text += '- see "a long quoted passage here" https://example.com/x\n'
        self.assertIn('quoted word for word', hook.decision_problems(text)[0])

    def test_decide_blocks_a_bad_brief(self):
        text = GOOD_BRIEF.replace(REC_PART, '')
        result = decide({'last_assistant_message': text})
        self.assertEqual(result['decision'], 'block')
        self.assertIn('fixed form', result['reason'])


THREE_OPTIONS = GOOD_BRIEF.replace(
    '    - **B: automatic sync with self-heal.** Cost: none.\n',
    '    - **B: automatic sync with self-heal.** Cost: none.\n'
    '    - **C: automatic sync without self-heal.** Cost: none.\n').replace(
    '- **B, automatic sync with self-heal:** a bad commit applies itself within minutes.\n',
    '- **B, automatic sync with self-heal:** a bad commit applies itself within minutes.\n'
    '- **C, automatic sync without self-heal:** the same risk, with drift left in place.\n')


class RecommendationTest(unittest.TestCase):
    """The Recommendation part of the decision-brief skill's skeleton (2027-01-01)."""

    def test_full_brief_with_three_options_accepted(self):
        self.assertEqual(hook.decision_problems(THREE_OPTIONS), [])
        self.assertIsNone(hook.decide({'last_assistant_message': THREE_OPTIONS}))

    def test_label_forms_accepted(self):
        for line in ['**Recommendation:** A, manual sync', '- **Recommendation: Option A**',
                     '## Recommendation: A', 'Recommendation: A (manual sync)']:
            text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', line)
            self.assertEqual(hook.decision_problems(text), [], line)

    def test_recommendation_only_in_a_paragraph_refused(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync',
                                  'Having weighed both, my recommendation is A, manual sync.')
        problems = hook.decision_problems(text)
        self.assertEqual(len(problems), 1)
        self.assertIn('"Recommendation: <letter>, <short name>" heading', problems[0])
        self.assertIn('not a recommendation inside a paragraph', problems[0])
        self.assertIn(hook.TEMPLATE, problems[0])

    def test_recommendation_naming_no_listed_option_refused(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', '### Recommendation: D, other')
        self.assertIn('naming one of the options (A, B)', hook.decision_problems(text)[0])

    def test_lowercase_word_is_not_a_letter(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', '### Recommendation: a manual sync')
        self.assertIn('"Recommendation: <letter>', hook.decision_problems(text)[0])

    def test_missing_why_refused(self):
        text = GOOD_BRIEF.replace('**Why:**\n\n- A bad commit never applies itself, and the quoted page '
                                  'shows automated sync stops after a failure.\n\n', '')
        problems = hook.decision_problems(text)
        self.assertEqual(len(problems), 1)
        self.assertIn('"**Why:**" label with at least one bullet', problems[0])
        self.assertNotIn('Why not the others:**" label', problems[0])

    def test_why_without_a_bullet_refused(self):
        text = GOOD_BRIEF.replace('- A bad commit never applies itself, and the quoted page',
                                  'A bad commit never applies itself, and the quoted page')
        self.assertIn('"**Why:**" label with at least one bullet', hook.decision_problems(text)[0])

    def test_missing_why_not_for_one_option_refused(self):
        text = THREE_OPTIONS.replace(
            '- **C, automatic sync without self-heal:** the same risk, with drift left in place.\n', '')
        problems = hook.decision_problems(text)
        self.assertEqual(len(problems), 1)
        self.assertIn('for option C, starting with its letter', problems[0])
        self.assertNotIn('option B', problems[0])

    def test_missing_why_not_label_refused(self):
        text = GOOD_BRIEF.replace('**Why not the others:**\n\n', '')
        self.assertIn('"**Why not the others:**" label with one line per option not chosen (B)',
                      hook.decision_problems(text)[0])

    def test_why_not_naming_the_letter_in_its_label_accepted(self):
        text = GOOD_BRIEF.replace(
            '**Why not the others:**\n\n- **B, automatic sync with self-heal:** a bad commit applies itself '
            'within minutes.\n', '**Why not B:** a bad commit applies itself within minutes.\n')
        self.assertEqual(hook.decision_problems(text), [])

    def test_recommendation_without_a_brief_is_not_checked(self):
        reply = ('Done. The reviewer\'s recommendation is to merge #1120 first.\n\n'
                 'Recommendation: merge in order.\n\n' + END)
        self.assertEqual(hook.decision_problems(reply), [])
        self.assertEqual(hook.answer_problems(reply), [])

    def test_decide_blocks_a_paragraph_recommendation(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', 'I recommend A.')
        result = decide({'last_assistant_message': text})
        self.assertEqual(result['decision'], 'block')
        self.assertIn(hook.TEMPLATE, result['reason'])

    def test_the_skill_example_passes(self):
        path = os.path.join(os.path.dirname(__file__), '..', '..', hook.TEMPLATE)
        with open(path, encoding='utf-8') as handle:
            skill = handle.read()
        example = skill.split('## Example', 1)[1].split('```text\n', 1)[1].split('```', 1)[0]
        self.assertEqual(hook.decision_problems(example), [])

    def test_two_options_named_refused(self):
        for line in ['### Recommendation: A or B', '**Recommendation:** A/B', '### Recommendation: A, B',
                     '### Recommendation: A and B, depending on cost']:
            text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', line)
            self.assertIn('"Recommendation: <letter>', hook.decision_problems(text)[0], line)

    def test_a_name_starting_with_an_article_accepted(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', '### Recommendation: A, A manual sync')
        self.assertEqual(hook.decision_problems(text), [])

    def test_fenced_skeleton_is_not_a_brief(self):
        reply = ('The skill is ready for review. Its skeleton:\n\n```text\n**Decision N of M: <title>**\n\n'
                 '**The problem:** <what is being built>\n\n### Recommendation: <letter>, <short name>\n```\n\n' + END)
        self.assertEqual(hook.decision_problems(reply), [])

    def test_fenced_draft_beside_a_good_brief_accepted(self):
        reply = GOOD_BRIEF.replace('## Open items', '```text\n**Decision 2 of 2: draft**\n```\n\n## Open items')
        self.assertEqual(hook.decision_problems(reply), [])


SECOND_BRIEF = GOOD_BRIEF.split('## Open items')[0].replace('Decision 1 of 2', 'Decision 2 of 2')
OPEN_ITEMS = '## Open items' + GOOD_BRIEF.split('## Open items')[1]


class TwoBriefsTest(unittest.TestCase):
    """Each brief ends at the next "Decision" line, and a reply holds one decision (2027-01-01)."""

    def test_broken_first_with_good_second_refused(self):
        first = SECOND_BRIEF.replace('Decision 2 of 2', 'Decision 1 of 2').replace(REC_PART, '')
        problems = hook.decision_problems(first + '\n' + SECOND_BRIEF + '\n' + OPEN_ITEMS)
        self.assertTrue(any('more than one decision' in p for p in problems))
        self.assertTrue(any('"Recommendation: <letter>' in p and '(brief 1 of 2)' in p for p in problems))
        self.assertFalse(any('(brief 2 of 2)' in p for p in problems))

    def test_good_first_with_broken_second_refused(self):
        first = SECOND_BRIEF.replace('Decision 2 of 2', 'Decision 1 of 2')
        second = SECOND_BRIEF.replace(REC_PART, '')
        problems = hook.decision_problems(first + '\n' + second + '\n' + OPEN_ITEMS)
        self.assertTrue(any('more than one decision' in p for p in problems))
        self.assertTrue(any('(brief 2 of 2)' in p for p in problems))
        self.assertFalse(any('(brief 1 of 2)' in p for p in problems))

    def test_two_good_briefs_refused_as_two_decisions(self):
        first = SECOND_BRIEF.replace('Decision 2 of 2', 'Decision 1 of 2')
        problems = hook.decision_problems(first + '\n' + SECOND_BRIEF + '\n' + OPEN_ITEMS)
        self.assertEqual(len(problems), 1)
        self.assertIn('Decisions are put one per reply', problems[0])
        self.assertIn('Decision 1 of 2', problems[0])
        self.assertIn('Decision 2 of 2', problems[0])

    def test_decide_blocks_two_decisions(self):
        first = SECOND_BRIEF.replace('Decision 2 of 2', 'Decision 1 of 2')
        result = decide({'last_assistant_message': first + '\n' + SECOND_BRIEF + '\n' + OPEN_ITEMS})
        self.assertEqual(result['decision'], 'block')
        self.assertIn('more than one decision', result['reason'])


class NoSecondBlockTest(unittest.TestCase):
    def test_no_second_block_in_a_row(self):
        text = GOOD_BRIEF.replace('### Recommendation: A, manual sync', 'I recommend A.')
        self.assertIsNone(hook.decide({'last_assistant_message': text, 'stop_hook_active': True}))


ANSWER_BRIEF = GOOD_BRIEF.replace('**Decision 1 of 2: CoreDNS sync mode**',
                                  '**Decision 1 of 1: Step 4.7, decision 11: CoreDNS sync mode**')


class ReplyAnswerTest(unittest.TestCase):
    """The written next reply answers a decision only beside its brief (2026-12-28)."""

    def test_answer_with_its_brief_accepted(self):
        for line in ['Reply: **4.7: A**', 'Reply: 4.7 decision 11: B', 'Reply: `4.7: C`']:
            self.assertEqual(hook.answer_problems(ANSWER_BRIEF + '\n' + line + '\n'), [], line)
        self.assertIsNone(decide({'last_assistant_message': ANSWER_BRIEF + '\nReply: **4.7: A**\n'}))

    def test_answer_without_any_brief_refused(self):
        reply = ('Done.\n\n## Open items\n\n- Decisions:\n    1. 5.6 decision 6: A recommended.\n'
                 '- Independent background work: 10 running\n' + PACE + '\nReply: **5.6: A**\n')
        problems = hook.answer_problems(reply)
        self.assertEqual(len(problems), 1)
        self.assertIn('No heading containing "Decision" names step 5.6', problems[0])
        self.assertIn('may answer a decision only when the same message contains', problems[0])
        result = decide({'last_assistant_message': reply})
        self.assertEqual(result['decision'], 'block')

    def test_brief_for_another_step_refused(self):
        problems = hook.answer_problems(ANSWER_BRIEF + '\nReply: **5.6: A**\n')
        self.assertIn('names step 5.6', problems[0])

    def test_similar_step_number_does_not_count(self):
        for other in ['14.7', '4.70', '4.7.1']:
            text = ANSWER_BRIEF.replace('Step 4.7,', 'Step ' + other + ',')
            self.assertNotEqual(hook.answer_problems(text + '\nReply: 4.7: A\n'), [], other)

    def test_incomplete_brief_refused(self):
        text = ANSWER_BRIEF.replace(REC_PART, '')
        problems = hook.answer_problems(text + '\nReply: 4.7: A\n')
        self.assertIn('lacks: a "Recommendation: <letter>', problems[0])

    def test_plain_heading_naming_the_step_accepted(self):
        text = ANSWER_BRIEF.replace('**Decision 1 of 1: Step 4.7, decision 11: CoreDNS sync mode**',
                                    '## Step 4.7, decision 11: CoreDNS sync mode')
        self.assertEqual(hook.answer_problems(text + '\nReply: 4.7: A\n'), [])

    def test_lines_that_answer_nothing_pass(self):
        for line in ['Reply: **next**', 'Reply: ssh open', 'Reply: reply-line rule: yes',
                     'Reply: Step 4.2 done, copy Step 4.3', 'Reply: send the 4.7 brief',
                     'Reply: 2.1: All matched']:
            self.assertEqual(hook.answer_problems('Done.\n\n' + line + '\n'), [], line)

    def test_only_the_last_reply_line_counts(self):
        reply = 'Earlier:\nReply: 5.6: A\n\nDone.\n\nReply: **next**\n'
        self.assertEqual(hook.answer_problems(reply), [])


class ScriptTest(unittest.TestCase):
    def run_hook(self, stdin):
        # An empty HOME: the hook finds no clones under ~/GitHub, so it runs no rl-agent-gh.
        env = dict(os.environ, HOME=NO_CLONES)
        return subprocess.run([sys.executable, str(HOOK)], input=stdin, capture_output=True,
                              text=True, check=False, env=env)

    def test_blocks_with_json(self):
        result = self.run_hook(json.dumps({'last_assistant_message': 'Reply: next'}))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['decision'], 'block')

    def test_silent_when_listed_or_bad_input(self):
        for stdin in [json.dumps({'last_assistant_message': 'a\n\n**Open items:**\n1. None\n- Independent background work: 10 running\n' + PACE + '' + FULL}), 'not json']:
            result = self.run_hook(stdin)
            self.assertEqual((result.returncode, result.stdout), (0, ''))


def floor_reply(count, extra='', pace=PACE):
    return ('Done.\n\n## Open items\n\n1. None\n'
            f'- Independent background work: {count} running\n' + pace + FULL + '\n' + extra)


class CountLineTest(unittest.TestCase):
    """The count line stays; the fixed agent counts are gone (decision log, 2026-12-29)."""

    def test_any_count_accepted_without_usage_figures(self):
        for count in (0, 1, 5, 10, 12):
            self.assertIsNone(decide({'last_assistant_message': floor_reply(count)}), count)

    def test_count_without_a_number_refused(self):
        reply = ('Done.\n\n## Open items\n\n1. None\n'
                 '- Independent background work: several running\n' + PACE + FULL + '\n')
        result = decide({'last_assistant_message': reply})
        self.assertIn('has no number', result['reason'])

    def test_bold_count_parsed(self):
        reply = ('Done.\n\n## Open items\n\n1. None\n'
                 '- Independent background work: **10** running\n' + PACE + FULL + '\n')
        self.assertIsNone(decide({'last_assistant_message': reply}))

    def test_pace_line_required(self):
        result = decide({'last_assistant_message': floor_reply(4, pace='')})
        self.assertEqual(result['decision'], 'block')
        self.assertIn('no "Pace:" line', result['reason'])

    def test_bold_pace_line_accepted_and_not_an_item(self):
        reply = floor_reply(4, pace='- **Pace:** five-hour 50% at 60% elapsed; none started.\n')
        self.assertIsNone(decide({'last_assistant_message': reply}))
        self.assertEqual(len(hook.action_items(reply)), 1)

    def test_pace_line_outside_the_section_does_not_count(self):
        reply = 'Pace: five-hour 50%.\n\n' + floor_reply(4, pace='')
        self.assertIn('no "Pace:" line', decide({'last_assistant_message': reply})['reason'])


def launch(agent):
    return entry('user', [{'type': 'tool_result', 'tool_use_id': 't' + agent, 'content': [
        {'type': 'text', 'text': f'Async agent launched successfully.\nagentId: {agent} (internal ID)'}]}])


def agent_call(agent, kind, description):
    """The Agent tool call whose result is launch(agent)."""
    return entry('assistant', [{'type': 'tool_use', 'id': 't' + agent, 'name': 'Agent', 'input': {
        'subagent_type': kind, 'description': description, 'prompt': 'x'}}])


def notification(agent, status='completed'):
    return entry('user', f'<task-notification>\n<task-id>{agent}</task-id>\n<status>{status}</status>\n</task-notification>')


AGENTS = [f'a{n:016x}' for n in range(1, 13)]
TEN = [launch(a) for a in AGENTS[:10]]  # ten agents running, for transcripts whose test is about something else


class RealCountTest(unittest.TestCase):
    def test_launched_agents_counted_until_they_end(self):
        path = transcript([entry('user', 'prompt')] + [launch(a) for a in AGENTS[:4]] + [
            notification(AGENTS[0]),
            entry('user', f'<agent-message from="{AGENTS[1]}">[Subagent hand-back] done</agent-message>'),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 'x', 'content': f'Successfully stopped task: {AGENTS[2]}'}]),
        ])
        self.assertEqual(hook.running_agents(path), {AGENTS[3]})

    def test_mid_task_message_does_not_end_the_agent(self):
        # An agent's message while it works is no hand-back: reading low would send back
        # every turn once the floor applies (review of #677).
        path = transcript([launch(AGENTS[0]), entry('user', f'<agent-message from="{AGENTS[0]}">\n'
                                                            'Brief rewritten: option C.</agent-message>')])
        self.assertEqual(hook.running_agents(path), {AGENTS[0]})

    def test_handback_ends_the_agent(self):
        path = transcript([launch(AGENTS[0]), entry('user', f'<agent-message from="{AGENTS[0]}">\n'
                                                            '[Subagent hand-back] The text below is the '
                                                            'final report.</agent-message>')])
        self.assertEqual(hook.running_agents(path), set())

    def test_failed_or_killed_notification_ends_but_running_does_not(self):
        path = transcript([launch(a) for a in AGENTS[:3]] + [
            notification(AGENTS[0], 'failed'), notification(AGENTS[1], 'killed'),
            notification(AGENTS[2], 'running')])
        self.assertEqual(hook.running_agents(path), {AGENTS[2]})

    def test_scanner_watchers_and_merge_waits_are_not_substantive(self):
        calls = [agent_call(AGENTS[0], 'rl-agent-scanner', 'Scan the five repos'),
                 agent_call(AGENTS[1], 'general-purpose', 'Watch PR #677 checks'),
                 agent_call(AGENTS[2], 'general-purpose', 'Merge wait for #600'),
                 agent_call(AGENTS[3], 'general-purpose', 'Wait for CI on infra #140'),
                 agent_call(AGENTS[4], 'rl-agent-prep', 'Build step 4.7 manifests'),
                 agent_call(AGENTS[5], 'rl-agent-reviewer', 'Review gitops #108')]
        path = transcript(calls + [launch(a) for a in AGENTS[:7]])
        self.assertEqual(hook.running_agents(path), {AGENTS[4], AGENTS[5], AGENTS[6]})

    def test_wait_or_watch_words_inside_a_description_still_count(self):
        # Only a description that starts with a wait or watch word is left out: these real
        # descriptions, dropped by the earlier word match, made the count read low (review of #677).
        counted = ['Rebase and fix waiting drafts', 'Push and merge waiting branches',
                   'Push everything waiting on SSH', 'AGENTS.md: never keep the operator waiting',
                   'Rules: US spelling and standing scanner']
        left_out = ['Watch CI on #677', 'Wait for merge of #600', 'Merge watch for infra #140',
                    'CI wait on gitops #108', 'Watching the docs build', 'Waits on #690']
        descriptions = counted + left_out
        calls = [agent_call(AGENTS[n], 'general-purpose', d) for n, d in enumerate(descriptions)]
        path = transcript(calls + [launch(a) for a in AGENTS[:len(descriptions)]])
        self.assertEqual(hook.running_agents(path), set(AGENTS[:len(counted)]))

    def test_summary_with_a_non_running_status_ends_the_agent(self):
        path = transcript([launch(a) for a in AGENTS[:2]] + [entry('user', [{
            'type': 'tool_result', 'tool_use_id': 'z', 'content':
            f'Task {AGENTS[0]} (type: local_agent) (status: completed)\n'
            f'Task {AGENTS[1]} (type: local_agent) (status: running)'}])])
        self.assertEqual(hook.running_agents(path), {AGENTS[1]})

    def test_resumed_agent_counts_again(self):
        path = transcript([launch(AGENTS[0]), notification(AGENTS[0]),
                           entry('user', [{'type': 'tool_result', 'tool_use_id': 'y',
                                           'content': '{"success":true,"resumedAgentId":"' + AGENTS[0] + '"}'}])])
        self.assertEqual(hook.running_agents(path), {AGENTS[0]})

    def test_notice_absorbed_mid_turn_ends_the_agent(self):
        # A notice that arrives while a turn runs is recorded only as a queue-operation entry and
        # a queued_command attachment, never as a user entry (found on 2026-12-30).
        note = (f'<task-notification>\n<task-id>{AGENTS[0]}</task-id>\n<status>completed</status>\n'
                '</task-notification>')
        handback = f'<agent-message from="{AGENTS[1]}">[Subagent hand-back] done</agent-message>'
        path = transcript([launch(a) for a in AGENTS[:3]] + [
            json.dumps({'type': 'queue-operation', 'operation': 'remove', 'content': note,
                        'reason': 'absorbed_mid_turn'}),
            json.dumps({'type': 'attachment', 'attachment': {'type': 'queued_command', 'prompt': handback}})])
        self.assertEqual(hook.running_agents(path), {AGENTS[2]})

    def test_a_queued_operator_prompt_without_a_notice_ends_nothing(self):
        path = transcript([launch(AGENTS[0]), json.dumps({'type': 'queue-operation', 'operation': 'enqueue',
                                                          'content': f'what is {AGENTS[0]} doing?'})])
        self.assertEqual(hook.running_agents(path), {AGENTS[0]})

    def test_shell_tasks_are_not_agents(self):
        path = transcript([notification('bwd4vz39d'), entry('user', 'Background command finished')])
        self.assertEqual(hook.running_agents(path), set())

    def test_unreadable_transcript_gives_none(self):
        self.assertIsNone(hook.running_agents('/nonexistent/t.jsonl'))

    def test_overstated_count_refused(self):
        path = transcript([entry('user', 'prompt')] + [launch(a) for a in AGENTS[:4]] +
                          [entry('assistant', [{'type': 'text', 'text': floor_reply(10)}])])
        result = decide({'transcript_path': path})
        self.assertIn('transcript shows 4', result['reason'])

    def test_true_count_accepted(self):
        path = transcript([entry('user', 'prompt')] + [launch(a) for a in AGENTS[:10]] +
                          [entry('assistant', [{'type': 'text', 'text': floor_reply(10)}])])
        self.assertIsNone(decide({'transcript_path': path}))

    def test_understated_count_accepted(self):
        path = transcript([entry('user', 'prompt')] + [launch(a) for a in AGENTS[:12]] +
                          [entry('assistant', [{'type': 'text', 'text': floor_reply(5)}])])
        self.assertIsNone(decide({'transcript_path': path}))


def tagged(content, origin=None, turn_origin=None, meta=None):
    """A user entry with the source fields Claude Code records."""
    data = {'type': 'user', 'message': {'role': 'user', 'content': content}}
    if origin:
        data['origin'] = {'kind': origin}
    if turn_origin:
        data['turnOrigin'] = turn_origin
    if meta is not None:
        data['isMeta'] = meta
    return json.dumps(data)


def reply_entry(text):
    return json.dumps({'type': 'assistant', 'message': {'role': 'assistant', 'stop_reason': 'end_turn',
                                                         'content': [{'type': 'text', 'text': text}]}})


OPERATOR = tagged('the operator asks', 'human', 'human')
DONE_NOTE = tagged(f'<task-notification>\n<task-id>{AGENTS[0]}</task-id>\n<status>completed</status>\n'
                   '</task-notification>', 'task-notification', 'task_notification')
HANDBACK = tagged('Agent hand-back: done', 'peer', 'peer', meta=True)
HOOK_FEEDBACK = tagged('Stop hook feedback:\nThe reply does not end with its Open items section.', meta=True)


class AgentTurnTest(unittest.TestCase):
    """No text on a turn with no operator message since the last reply, except a usage stop or a
    closed SSH connection (2026-12-28; quiet-interface decision 3, B, 2026-12-31)."""

    def decide(self, lines, reply):
        return decide({'transcript_path': transcript(TEN + lines), 'last_assistant_message': reply})

    def test_notification_turn_accepts_only_an_empty_reply(self):
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        self.assertTrue(hook.agent_turn(transcript(lines)))
        self.assertIsNone(decide({'transcript_path': transcript(TEN + lines)}))
        self.assertIsNone(self.decide(lines, ''))
        result = self.decide(lines, 'Recorded.')
        self.assertEqual(result['reason'], hook.QUIET_REASON)
        self.assertEqual(result['short'], hook.QUIET_REASON.short + ' (full text: ' + hook.REASON_FILE_TEXT + ')')

    def test_usage_stop_and_closed_ssh_lines_pass(self):
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE, WAKE[0], WAKE[1]]
        for reply in ('The SSH connection has closed: pushes wait for `ssh -T git@github.com`.',
                      'The usage limit is reached; agents stop at 19:21.',
                      'Agents stopped at threshold: 4 agents; restart 19:21 New York.'):
            self.assertEqual(hook.quiet_problems(reply), [], reply)
        for reply in ('Nothing needs your hands yet. Three things are in progress.', 'Merged #12.',
                      'Agents stopped at threshold: none.\nAlso merged #12.'):
            self.assertEqual(hook.quiet_problems(reply), [hook.QUIET_REASON], reply)
        self.assertIsNone(self.decide(lines, 'The usage limit is reached; agents stop at 19:21.'))

    def test_handback_turn_refuses_text(self):
        self.assertIsNotNone(self.decide([OPERATOR, reply_entry('x' + END), HANDBACK], 'Merged.'))
        self.assertIsNone(self.decide([OPERATOR, reply_entry('x' + END), HANDBACK], ''))

    def test_several_agents_in_one_turn_accepted(self):
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE, HANDBACK, DONE_NOTE]
        self.assertIsNone(self.decide(lines, ''))
        self.assertIsNotNone(self.decide(lines, 'Merged.'))

    def test_operator_turn_still_needs_open_items(self):
        result = self.decide([reply_entry('x' + END), OPERATOR], 'Done.')
        self.assertTrue(result['reason'].startswith(hook.REASON))

    def test_operator_message_with_a_notification_is_an_operator_turn(self):
        for lines in ([reply_entry('x' + END), OPERATOR, DONE_NOTE],
                      [reply_entry('x' + END), DONE_NOTE, tagged('queued prompt', 'human', 'peer')]):
            self.assertFalse(hook.agent_turn(transcript(lines)))
            self.assertTrue(self.decide(lines, 'Done.')['reason'].startswith(hook.REASON))

    def test_operator_message_before_an_unfinished_reply_counts(self):
        # The operator's message, then a notice before any reply ended: still an operator turn.
        lines = [reply_entry('x' + END), OPERATOR,
                 entry('assistant', [{'type': 'text', 'text': 'Working on it.'}]), DONE_NOTE]
        self.assertFalse(hook.agent_turn(transcript(lines)))

    def test_hook_feedback_keeps_the_turn_kind(self):
        agent = [OPERATOR, reply_entry('x' + END), DONE_NOTE, reply_entry('long reply'), HOOK_FEEDBACK]
        self.assertTrue(hook.agent_turn(transcript(agent)))
        operator = [reply_entry('x' + END), OPERATOR, reply_entry('Done.'), HOOK_FEEDBACK]
        self.assertFalse(hook.agent_turn(transcript(operator)))

    def test_tool_results_are_not_input(self):
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE, launch(AGENTS[11])]
        self.assertTrue(hook.agent_turn(transcript(lines)))

    def test_entries_without_source_fields_are_operator_turns(self):
        # Fail safe: a plain user entry, an unknown origin, or a meta entry alone is no agent turn.
        for last in (entry('user', 'prompt'), tagged('x', 'something-new'),
                     tagged('Stop hook feedback: x', meta=True)):
            self.assertFalse(hook.agent_turn(transcript([reply_entry('x' + END), last])), last)

    def test_older_notification_without_origin_is_an_agent_turn(self):
        lines = [OPERATOR, reply_entry('x' + END), notification(AGENTS[0])]
        self.assertTrue(hook.agent_turn(transcript(lines)))

    def test_unreadable_or_missing_transcript_is_an_operator_turn(self):
        self.assertFalse(hook.agent_turn('/nonexistent/t.jsonl'))
        self.assertFalse(hook.agent_turn(''))
        self.assertTrue(decide({'last_assistant_message': 'Done.'})['reason'].startswith(hook.REASON))

    def test_other_checks_still_apply_on_an_agent_turn(self):
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        result = self.decide(lines, 'Run ssh -T git@github.com now.')
        self.assertEqual(result['reason'], hook.QUIET_REASON + '\n\n' + hook.SSH_REASON)
        result = self.decide(lines, GOOD_BRIEF.split('### Recommendation')[0])
        self.assertIn('a "Recommendation: <letter>', result['reason'])


if __name__ == '__main__':
    unittest.main()


NOW = 1798500000  # 2026-12-28 18:20 New York
RESET = NOW + 3600  # the five-hour window resets 2026-12-28 19:20 New York


class UsageStopTest(unittest.TestCase):
    """The stop on readings, on every turn (decision log, 2026-12-29 and 2026-12-30)."""

    def setUp(self):
        self.dir = Path(STATE_HOME) / 'russetleaf'
        self.dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for name in ('usage.json', 'usage-threshold', 'usage-history.json', 'presence-override'):
            (self.dir / name).unlink(missing_ok=True)

    def away(self, until=None):
        (self.dir / 'presence-override').write_text(json.dumps({'mode': 'away', 'until': until, 'set_at': NOW}),
                                                    encoding='utf-8')

    def save(self, five=95.0, seven=40.0, saved=NOW - 60, five_reset=RESET, seven_reset=RESET + 86400):
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': five, 'five_hour_resets_at': five_reset,
            'seven_day_used_percentage': seven, 'seven_day_resets_at': seven_reset,
            'saved_at': saved}), encoding='utf-8')

    def decide(self, reply='Done.', lines=None):
        data = {'last_assistant_message': reply}
        if lines is not None:
            data['transcript_path'] = transcript(lines)
        return decide(data, now=NOW)

    def agent_lines(self, wake=True):
        """An agent-only turn; with wake, a background command running (so the resume check
        passes)."""
        return (WAKE if wake else []) + [tagged('<task-notification>done</task-notification>',
                                                origin='task-notification')]

    # A one-shot resume for 19:21 New York, the restart one minute after the reset at RESET.
    RESTART_CRON = cron_create('21 19 28 12 *', when=NOW - 30)

    def test_over_threshold_blocks_an_agent_turn(self):
        self.save()
        result = self.decide('', self.agent_lines())
        self.assertIn('calls for the stop in the five-hour window', result['reason'])
        self.assertIn('95% used, at or above the 90% stop', result['reason'])
        self.assertIn('2026-12-28 19:21 New York, one minute after 2026-12-28 19:20', result['reason'])

    def history(self, five_now, rate=0.5):
        (self.dir / 'usage-history.json').write_text(json.dumps([
            {'t': NOW - m * 60, 'five_hour': five_now - rate * m, 'seven_day': 40.0}
            for m in range(15, -1, -1)]), encoding='utf-8')

    def test_no_projected_stop_before_90(self):
        # 89% rising 1 point a minute: the removed projection stopped here; readings do not.
        self.save(five=89.0)
        self.history(89.0, rate=1.0)
        self.assertIsNone(self.decide('', self.agent_lines()))

    def test_stale_sample_pair_never_stops(self):
        # The false stop of 2026-12-30: a stale 71, then 72 nine seconds later.
        self.save(five=80.0, seven=72.0)
        (self.dir / 'usage-history.json').write_text(json.dumps([
            {'t': NOW - 69, 'five_hour': 80.0, 'seven_day': 71.0},
            {'t': NOW - 60, 'five_hour': 80.0, 'seven_day': 72.0}]), encoding='utf-8')
        self.assertIsNone(self.decide('', self.agent_lines()))

    def test_away_stops_at_97(self):
        self.away()
        self.save(five=95.0, seven=90.0)  # the week ahead of its line: no floor either
        self.assertIsNone(self.decide('', self.agent_lines()))
        self.save(five=97.0)
        self.assertIn('97% used, at or above the 97% stop (away)', self.decide('', self.agent_lines())['reason'])

    def test_known_return_soon_after_the_reset_sets_the_restart(self):
        # Away until 19:50, half an hour after the five-hour reset at 19:20: restart at the return.
        self.away(until=RESET + 1800)
        self.save(five=97.0)
        result = self.decide('', self.agent_lines())
        self.assertIn('for 2026-12-28 19:50 New York, the operator\'s known return', result['reason'])

    def test_restart_after_the_later_reset(self):
        self.save(five=95.0, seven=99.6)
        result = self.decide('', self.agent_lines())
        self.assertIn('five-hour and seven-day window', result['reason'])
        self.assertIn('2026-12-29 19:21 New York', result['reason'])

    def test_under_threshold_passes(self):
        self.save(five=89.0)
        self.assertIsNone(self.decide('', self.agent_lines()))

    def test_threshold_file_is_used(self):
        self.save(five=75.0)
        (self.dir / 'usage-threshold').write_text('70\n', encoding='utf-8')
        self.assertIn('the threshold of 70%', self.decide('', self.agent_lines())['reason'])

    def test_missing_stale_or_passed_figures_never_block(self):
        self.assertIsNone(self.decide('', self.agent_lines()))
        self.save(saved=NOW - 6 * 3600 - 1)
        self.assertIsNone(self.decide('', self.agent_lines()))
        self.save(five_reset=NOW - 1, seven=90.0)  # the seven-day window ahead of its line: no floor
        self.assertIsNone(self.decide('', self.agent_lines()))
        (self.dir / 'usage.json').write_text('not json', encoding='utf-8')
        self.assertIsNone(self.decide('', self.agent_lines()))

    def test_stopped_line_in_the_reply_passes(self):
        self.save()
        reply = 'Agents stopped at threshold: 4 agents; restart 2026-12-28 19:21 New York.'
        self.assertIsNone(self.decide(reply, self.RESTART_CRON + self.agent_lines(wake=False)))

    def test_stopped_line_without_a_scheduled_restart_blocks(self):
        # Nothing ends with no way back (2026-12-30): the stop recorded, nothing to wake the session.
        self.save()
        reply = 'Agents stopped at threshold: 4 agents; restart 2026-12-28 19:21 New York.'
        result = self.decide(reply, self.agent_lines(wake=False))
        self.assertIn('Nothing will wake this session', result['reason'])
        self.assertIn('2026-12-28 19:26 New York or earlier', result['reason'])
        self.assertIn('until the restart at 19:21 New York', result['reason'])
        self.assertNotIn('calls for the stop', result['reason'])

    def test_restart_scheduled_after_the_deadline_blocks(self):
        self.save()
        reply = 'Agents stopped at threshold: 4 agents.'
        late = cron_create('51 19 28 12 *', when=NOW - 30)
        result = self.decide(reply, late + self.agent_lines(wake=False))
        self.assertIn('The resume scheduled for 2026-12-28 19:51 New York is after that', result['reason'])

    def stopped_entry(self, when):
        return json.dumps({'type': 'assistant', 'timestamp': when, 'message': {
            'role': 'assistant', 'stop_reason': 'end_turn',
            'content': [{'type': 'text', 'text': '**Agents stopped at threshold:** 4 agents.'}]}})

    def test_stopped_line_earlier_in_the_window_passes(self):
        self.save()
        lines = [self.stopped_entry('2026-12-28T22:00:00Z')] + self.RESTART_CRON + self.agent_lines(wake=False)
        self.assertIsNone(self.decide('', lines))

    def test_stopped_line_before_the_window_blocks(self):
        self.save()
        lines = [self.stopped_entry('2026-12-28T10:00:00Z')] + self.agent_lines()
        self.assertIsNotNone(self.decide('', lines))

    def test_launch_after_the_stopped_line_blocks_again(self):
        self.save()
        lines = [self.stopped_entry('2026-12-28T22:00:00Z'), launch('a1234567890')] + self.agent_lines()
        self.assertIsNotNone(self.decide('', lines))

    def test_operator_turn_gets_both_reasons(self):
        self.save()
        result = self.decide('Done.', [entry('user', 'go on')])
        self.assertTrue(result['reason'].startswith('Claude usage calls for the stop'))
        self.assertIn(hook.REASON, result['reason'])

    def test_never_blocks_twice_in_a_row(self):
        self.save()
        self.assertIsNone(decide({'stop_hook_active': True, 'last_assistant_message': ''}, now=NOW))


# At NOW, the five-hour window (reset in 1 hour) is 80% elapsed; the seven-day window (reset in
# 3.5 days, 16.8 windows) is half elapsed, so its target line is 49.95%. With 45% used, the week
# is 4.95 points behind at a budget of 55 / 16.8 = 3.27 points a window: 1.51 windows, so the
# proportional-integral step gives 4 + 4 x 1.51 = 10.05, a floor of 11 and a ceiling of 15. At
# the default exchange rate (0.25) the five-hour target is 13.1%, its line 10.5%.
SEVEN_RESET = NOW + 84 * 3600
# NOW is 18:20 New York: a run at 18:05 is 15 minutes old, one at 17:40 is 40.
SCANNER_LINE = '- No background work available: the scanner\'s run at 18:05 New York found nothing.\n'
OLD_SCANNER_LINE = '- No background work available: the scanner\'s run at 17:40 New York found nothing.\n'
FLOOR_AGENTS = [f'a{n:016x}' for n in range(0x100, 0x114)]


class PaceTest(unittest.TestCase):
    """Background work paced to the usage windows (decision log, 2026-12-29)."""

    def setUp(self):
        self.dir = Path(STATE_HOME) / 'russetleaf'
        self.dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        (self.dir / 'usage.json').unlink(missing_ok=True)

    def save(self, five=10.0, seven=45.0, saved=NOW - 60, five_reset=RESET, seven_reset=SEVEN_RESET):
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': five, 'five_hour_resets_at': five_reset,
            'seven_day_used_percentage': seven, 'seven_day_resets_at': seven_reset,
            'saved_at': saved}), encoding='utf-8')

    def decide(self, reply, lines):
        return decide({'last_assistant_message': reply, 'transcript_path': transcript(lines)}, now=NOW)

    def test_the_hook_uses_the_plan_of_claude_usage(self):
        record = {'five_hour_used_percentage': 10.0, 'five_hour_resets_at': RESET,
                  'seven_day_used_percentage': 45.0, 'seven_day_resets_at': SEVEN_RESET, 'saved_at': NOW}
        plan = hook.usage.pace_plan(record, [], NOW)
        self.assertAlmostEqual(plan['line'], 49.95)
        self.assertEqual((plan['agents_floor'], plan['agents_ceiling'], plan['ceiling']), (11, 15, 75.0))

    def test_no_plan_without_the_weekly_figures(self):
        record = {'five_hour_used_percentage': 30.0, 'five_hour_resets_at': RESET,
                  'seven_day_used_percentage': None, 'seven_day_resets_at': None, 'saved_at': NOW}
        self.assertIsNone(hook.usage.pace_plan(record, [], NOW))

    def test_behind_without_agents_refused(self):
        self.save()
        result = self.decide(floor_reply(0), [OPERATOR])
        self.assertIn('behind the pace', result['reason'])
        self.assertIn('seven-day 45% used against a target line of 50% (5 points behind)', result['reason'])
        self.assertIn('floor of 11 substantive agents running (ceiling 15)', result['reason'])

    def test_one_launch_no_longer_excuses_a_large_gap(self):
        # The incident of 2026-12-29: one agent per turn passed at any gap.
        self.save()
        result = self.decide(floor_reply(1), [OPERATOR, launch(AGENTS[0])])
        self.assertIn('behind the pace', result['reason'])

    def test_behind_with_the_floor_running_accepted(self):
        self.save()  # 1.51 windows behind: a floor of 11
        lines = [launch(a) for a in FLOOR_AGENTS[:11]] + [OPERATOR]
        self.assertIsNone(self.decide(floor_reply(11), lines))

    def test_agents_launched_before_the_operator_message_count_while_running(self):
        self.save()
        lines = [launch(a) for a in FLOOR_AGENTS[:11]] + [reply_entry('x' + END), OPERATOR]
        self.assertIsNone(self.decide(floor_reply(11), lines))

    def test_a_resumed_agent_counts_again(self):
        self.save()
        resumed = entry('user', [{'type': 'tool_result', 'tool_use_id': 'r',
                                  'content': '{"success":true,"resumedAgentId":"' + FLOOR_AGENTS[0] + '"}'}])
        lines = [launch(a) for a in FLOOR_AGENTS[:11]] + [notification(FLOOR_AGENTS[0]), OPERATOR]
        self.assertIn('behind the pace', self.decide(floor_reply(10), lines)['reason'])
        self.assertIsNone(self.decide(floor_reply(11), lines + [resumed]))

    def test_behind_with_a_fresh_empty_scanner_list_accepted(self):
        # I1-161 as changed on 2027-01-02: rl-agent-scanner's list alone, with no line.
        self.save()
        self.addCleanup(work_list(0, run='2026-12-28 18:05').unlink, missing_ok=True)
        self.assertIsNone(self.decide(floor_reply(0), WAKE + [OPERATOR]))

    def test_no_work_line_alone_is_no_escape(self):
        self.save()
        (Path(STATE_HOME) / 'russetleaf' / 'independent-work.md').unlink(missing_ok=True)
        for line in (SCANNER_LINE, OLD_SCANNER_LINE, '- No background work available: every queue is empty.\n'):
            result = self.decide(floor_reply(0, line), [OPERATOR])
            self.assertIn('behind the pace', result['reason'], line)

    def test_week_ahead_of_its_line_accepted(self):
        self.save(seven=55.0)  # 1.9 windows ahead: the step gives a floor of 0
        self.assertIsNone(self.decide(floor_reply(0), WAKE + [OPERATOR]))

    def test_five_hour_window_at_its_ceiling_accepted(self):
        self.save(five=75.0)  # the week behind, but the five-hour window is at its 75% ceiling
        self.assertIsNone(self.decide(floor_reply(0), WAKE + [OPERATOR]))

    def test_five_hour_window_ahead_of_its_line_accepted_with_the_week_on_its_line(self):
        self.save(five=20.0, seven=50.0)  # the week on its line; the five-hour line is 9.5%
        self.assertIsNone(self.decide(floor_reply(0), WAKE + [OPERATOR]))

    def test_five_hour_window_ahead_of_its_line_refused_with_the_week_behind(self):
        self.save(five=20.0)  # the week behind: only the ceiling and the stops limit the agents
        self.assertIn('floor of 11', self.decide(floor_reply(0), [OPERATOR])['reason'])

    def test_five_hour_window_alone_sets_no_floor(self):
        self.save(seven=None, seven_reset=None)
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))

    def test_idle_and_away_keep_the_floor_and_raise_the_ceiling(self):
        presence = {'mode': 'away', 'return_at': None}
        record = {'five_hour_used_percentage': 10.0, 'five_hour_resets_at': RESET,
                  'seven_day_used_percentage': 45.0, 'seven_day_resets_at': SEVEN_RESET, 'saved_at': NOW}
        away = hook.usage.pace_plan(record, [], NOW, presence)
        idle = hook.usage.pace_plan(record, [], NOW, {'mode': 'idle', 'return_at': None})
        self.assertEqual((away['ceiling'], away['agents_floor']), (97.0, 11))
        self.assertEqual((idle['ceiling'], idle['agents_floor']), (87.5, 11))

    def test_missing_or_stale_figures_never_block(self):
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))
        self.save(saved=NOW - 6 * 3600 - 1)
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))
        (self.dir / 'usage.json').write_text('not json', encoding='utf-8')
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))

    def test_agent_turn_paced(self):
        self.save()
        result = self.decide('Merged.', [OPERATOR, reply_entry('x' + END), DONE_NOTE])
        self.assertIn('behind the pace', result['reason'])


def work_list(rows, age=60, run='2026-12-28 18:10'):
    """Write independent-work.md with rows queued tasks, its mtime age seconds before NOW, and
    the scanner's run time run (New York)."""
    path = Path(STATE_HOME) / 'russetleaf' / 'independent-work.md'
    table = '\n'.join(f'| russetleaf-docs | task {n} | step 1.{n} | prep | 2 |' for n in range(rows))
    path.write_text(f'Scanner run: {run} America/New_York\n\n**Independent work:**\n\n'
                    '| Repo | Task | Source | Agent | Hours |\n| --- | --- | --- | --- | --- |\n'
                    + (table or 'None found') + '\n\n**Merge-ready:**\n\n| Repo | Pull request | Unblocks | Hours |\n'
                    '| --- | --- | --- | --- |\n| russetleaf-docs | #1 x | y | 1 |\n', encoding='utf-8')
    os.utime(path, (NOW - age, NOW - age))
    return path


class PaceFloorTest(unittest.TestCase):
    """A floor of running agents from the proportional-integral step, on every turn (decision
    log, 2026-12-29: two agents ran for over an hour with the five-hour window 6% used against a
    19-23% target; 2026-12-30: even-flow pacing on the weekly limit)."""

    def setUp(self):
        self.dir = Path(STATE_HOME) / 'russetleaf'
        self.dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for name in ('usage.json', 'independent-work.md', 'usage-history.json', 'usage-threshold'):
            (self.dir / name).unlink(missing_ok=True)

    def save(self, five=10.0, seven=45.0, saved=NOW - 60):
        # The week 4.95 points (1.51 windows) behind its line: a floor of 11 (see SEVEN_RESET).
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': five, 'five_hour_resets_at': RESET,
            'seven_day_used_percentage': seven, 'seven_day_resets_at': SEVEN_RESET,
            'saved_at': saved}), encoding='utf-8')

    def decide(self, reply, lines):
        return decide({'last_assistant_message': reply, 'transcript_path': transcript(lines)}, now=NOW)

    def running(self, n):
        return [launch(a) for a in FLOOR_AGENTS[:n]]

    def test_floor_follows_the_gap(self):
        floors = []
        for seven in (60.0, 55.0, 50.0, 45.0, 40.0, 10.0):
            self.save(seven=seven)
            floors.append(hook.usage.pace_plan(hook.usage.load(), [], NOW)['agents_floor'])
        self.assertEqual(floors, [0, 0, 4, 11, 16, 16])

    def test_integral_from_saved_samples_raises_the_floor(self):
        self.save(seven=50.0)
        (self.dir / 'usage-history.json').write_text(json.dumps([
            {'t': NOW - m * 600, 'five_hour': 5.0, 'seven_day': 45.0, 'seven_day_resets_at': SEVEN_RESET}
            for m in range(30)]), encoding='utf-8')
        result = self.decide(floor_reply(4), self.running(4) + [OPERATOR])
        self.assertIn('behind the pace', result['reason'])

    def test_behind_with_2_running_sent_back(self):
        self.save()
        work_list(12)
        result = self.decide(floor_reply(2), self.running(2) + [OPERATOR])
        self.assertIn('5 points behind', result['reason'])
        self.assertIn('floor of 11', result['reason'])
        self.assertIn('shows 2', result['reason'])
        self.assertIn('start 9 agents from ~/.local/state/russetleaf/independent-work.md or run rl-agent-scanner',
                      result['reason'])
        self.assertNotIn('run the scanner first', result['reason'])

    def test_behind_with_11_running_accepted(self):
        self.save()
        self.assertIsNone(self.decide(floor_reply(11), self.running(11) + [OPERATOR]))

    def test_agent_only_turn_behind_with_too_few_sent_back(self):
        self.save()
        lines = self.running(11) + [OPERATOR, reply_entry('x' + END), tagged(
            f'<task-notification>\n<task-id>{FLOOR_AGENTS[0]}</task-id>\n<status>completed</status>\n'
            '</task-notification>', 'task-notification', 'task_notification')]
        self.assertTrue(hook.agent_turn(transcript(lines)))
        for reply in ('Recorded.', ''):
            result = self.decide(reply, lines)
            self.assertIn('start 1 agents', result['reason'], reply)
        self.assertIsNotNone(decide({'transcript_path': transcript(lines)}, now=NOW))

    def test_agent_only_turn_with_the_floor_met_accepts_no_text(self):
        self.save()
        lines = self.running(12) + [OPERATOR, reply_entry('x' + END), tagged(
            f'<task-notification>\n<task-id>{FLOOR_AGENTS[0]}</task-id>\n<status>completed</status>\n'
            '</task-notification>', 'task-notification', 'task_notification')]
        self.assertIsNone(self.decide('', lines))
        self.assertIsNone(decide({'transcript_path': transcript(lines)}, now=NOW))

    def test_agent_only_turn_escapes_on_the_scanner_list_alone(self):
        # The turn holds no text (quiet-interface decision 3), so the scanner's fresh empty list
        # is the escape; a stale or non-empty list is not.
        self.save()
        lines = WAKE + [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        work_list(0, run='2026-12-28 18:05')
        self.assertIsNone(self.decide('', lines))
        work_list(0, run='2026-12-28 17:40')
        self.assertIn('scanner list under 30 min old', self.decide('', lines)['short'])
        work_list(3, run='2026-12-28 18:05')
        self.assertIsNotNone(self.decide('', lines))
        (self.dir / 'independent-work.md').unlink()
        self.assertIsNotNone(self.decide('', lines))

    def test_agent_only_turn_sends_back_a_fresh_no_work_line(self):
        # Quiet-interface decision 5, A (2027-01-02): on an agent-only turn the escape is the
        # scanner's list alone, and the I1-161 line is text like any other, even when fresh.
        self.save()
        lines = WAKE + [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        self.assertEqual(hook.quiet_problems(SCANNER_LINE), [hook.QUIET_REASON])
        # With no saved list there is no escape, and the fresh line gives none either.
        (self.dir / 'independent-work.md').unlink(missing_ok=True)
        result = self.decide(SCANNER_LINE, lines)
        self.assertIn(hook.QUIET_REASON, result['reason'])
        self.assertIn('start 11 agents', result['reason'])
        # With the fresh empty list, the floor passes, but the line is still sent back as text;
        # the empty reply passes.
        work_list(0, run='2026-12-28 18:05')
        self.assertEqual(self.decide(SCANNER_LINE, lines)['reason'], hook.QUIET_REASON)
        self.assertIsNone(self.decide('', lines))

    def test_the_list_is_the_escape_on_every_turn(self):
        # I1-161 as changed on 2027-01-02 (the operator's answer C): the list alone, no line.
        work_list(0, run='2026-12-28 18:05')
        self.assertTrue(hook.escape_found(NOW))
        (self.dir / 'independent-work.md').unlink()
        self.assertFalse(hook.escape_found(NOW))

    def test_agent_only_turn_refuses_a_stale_no_work_line(self):
        # The floor unmet but the line's run 40 minutes old: no escape, and the line is text.
        self.save()
        lines = WAKE + [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        (self.dir / 'independent-work.md').unlink(missing_ok=True)
        result = self.decide(OLD_SCANNER_LINE, lines)
        self.assertIn(hook.QUIET_REASON, result['reason'])
        self.assertIn('start 11 agents', result['reason'])
        for line in ('- No background work available: every queue is empty.\n',
                     '- No background work available: the scanner found nothing.\n'):
            self.assertIn(hook.QUIET_REASON, self.decide(line, lines)['reason'], line)

    def test_agent_only_turn_refuses_the_no_work_line_with_the_floor_met(self):
        # A fresh line, but the floor is met: no escape is needed, so the line is text.
        self.save()
        lines = self.running(12) + [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        (self.dir / 'independent-work.md').unlink(missing_ok=True)
        self.assertIsNone(self.decide('', lines))
        self.assertEqual(self.decide(SCANNER_LINE, lines)['reason'], hook.QUIET_REASON)
        self.save(seven=55.0)  # ahead of the line: a floor of 0
        self.assertEqual(self.decide(SCANNER_LINE, lines)['reason'], hook.QUIET_REASON)

    def test_ahead_accepted(self):
        self.save(seven=55.0)
        self.assertIsNone(self.decide(floor_reply(0), WAKE + [OPERATOR]))
        self.assertIsNone(self.decide('', WAKE + [OPERATOR, reply_entry('x' + END), DONE_NOTE]))

    def test_stale_or_missing_usage_never_blocks(self):
        agent_lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))
        self.assertIsNone(self.decide('', agent_lines))
        self.save(saved=NOW - 6 * 3600 - 1)
        self.assertIsNone(self.decide(floor_reply(0), [OPERATOR]))
        self.assertIsNone(self.decide('', agent_lines))
        (self.dir / 'usage.json').write_text('not json', encoding='utf-8')
        self.assertIsNone(self.decide('', agent_lines))

    def test_fresh_empty_list_accepted_with_or_without_a_line(self):
        # On an operator turn a leftover line is plain text: neither needed nor an escape.
        self.save()
        work_list(0, run='2026-12-28 18:05')
        self.assertIsNone(self.decide(floor_reply(2), self.running(2) + [OPERATOR]))
        self.assertIsNone(self.decide(floor_reply(2, SCANNER_LINE), self.running(2) + [OPERATOR]))

    def test_unreadable_transcript_never_blocks_the_floor(self):
        self.save()
        self.assertIsNone(decide({'last_assistant_message': floor_reply(0)}, now=NOW))

    def test_missing_work_list_says_run_the_scanner_first(self):
        self.save()
        result = self.decide(floor_reply(2), self.running(2) + [OPERATOR])
        self.assertIn('run the scanner first', result['reason'])

    def test_old_work_list_says_run_the_scanner_first(self):
        self.save()
        work_list(20, age=61 * 60)
        result = self.decide(floor_reply(2), self.running(2) + [OPERATOR])
        self.assertIn('run the scanner first', result['reason'])
        self.assertIn('older than 60 minutes', result['reason'])

    def test_short_work_list_says_run_the_scanner_first(self):
        self.save()
        work_list(3)
        self.assertEqual(hook.queued_tasks(self.dir / 'independent-work.md'), 3)
        result = self.decide(floor_reply(2), self.running(2) + [OPERATOR])
        self.assertIn('run the scanner first', result['reason'])
        self.assertIn('3 queued tasks', result['reason'])

    def test_empty_work_list_counts_none(self):
        work_list(0)
        self.assertEqual(hook.queued_tasks(self.dir / 'independent-work.md'), 0)

    # I1-161 as changed on 2027-01-02: rl-agent-scanner's list must record a run less than 30
    # minutes old and hold no independent work; NOW is 18:10 on 2026-12-28.
    def test_list_for_a_stale_run_refused(self):
        self.save()
        for run in ('2026-12-28 17:40', '2026-12-27 18:05'):
            work_list(0, run=run)
            result = self.decide(floor_reply(2), self.running(2) + [OPERATOR])
            self.assertIn('behind the pace', result['reason'], run)

    def test_list_with_work_refused(self):
        self.save()
        work_list(3, run='2026-12-28 18:05')
        result = self.decide(floor_reply(2, SCANNER_LINE), self.running(2) + [OPERATOR])
        self.assertIn('behind the pace', result['reason'])

    def test_missing_or_unreadable_list_gives_no_escape(self):
        self.save()
        (self.dir / 'independent-work.md').unlink(missing_ok=True)
        self.assertIn('behind the pace',
                      self.decide(floor_reply(2, SCANNER_LINE), self.running(2) + [OPERATOR])['reason'])
        (self.dir / 'independent-work.md').write_text('no run line here\n', encoding='utf-8')
        self.assertIn('behind the pace',
                      self.decide(floor_reply(2, SCANNER_LINE), self.running(2) + [OPERATOR])['reason'])

    def test_stop_due_skips_the_floor(self):
        # A window that calls for the stop orders the agents stopped; the floor never asks for more.
        self.save()  # a floor of 11, with the operator's fixed threshold of 10% reached
        (self.dir / 'usage-threshold').write_text('10\n', encoding='utf-8')
        restart = cron_create('21 19 28 12 *', when=NOW - 30)  # one minute after the reset
        lines = restart + [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        result = self.decide('Agents stopped at threshold: none running; restart 19:21.', lines)
        self.assertIsNone(result)


INFRA_RUN = 23456789012
INFRA_URL = f'https://github.com/russetleaf/russetleaf-infra/actions/runs/{INFRA_RUN}'
# 19 hours before NOW, as apply run #42 waited on 2026-12-30.
INFRA_JSON = json.dumps([{'databaseId': INFRA_RUN, 'url': INFRA_URL, 'workflowName': 'apply',
                          'createdAt': '2026-12-28T04:20:00Z'}])


class WaitingApprovalsTest(unittest.TestCase):
    """Runs waiting for a deployment approval are hand-offs (decision log, 2026-12-30)."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        for repo in ('russetleaf-docs', 'russetleaf-infra'):
            os.makedirs(os.path.join(self.root, repo, '.git'))
        self.saved = hook.CLONE_ROOT, hook.AGENT_GH, hook.WAITING_TIMEOUT
        hook.CLONE_ROOT = self.root
        hook.AGENT_GH = os.path.join(self.root, 'rl-agent-gh')
        self.state = Path(STATE_HOME) / 'russetleaf'
        self.state.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        hook.CLONE_ROOT, hook.AGENT_GH, hook.WAITING_TIMEOUT = self.saved
        (self.state / 'open-items.md').unlink(missing_ok=True)

    def fake(self, infra=INFRA_JSON, other='[]', extra=''):
        """A stand-in rl-agent-gh that prints infra's JSON in the infra clone, other elsewhere,
        and records its arguments."""
        log = os.path.join(self.root, 'calls.log')
        Path(hook.AGENT_GH).write_text(
            '#!/bin/sh\n'
            f'echo "$(basename "$PWD") $*" >> {log}\n' + extra +
            'case "$(basename "$PWD")" in\n'
            f"  russetleaf-infra) printf '%s\\n' '{infra}' ;;\n"
            f"  *) printf '%s\\n' '{other}' ;;\n"
            'esac\n', encoding='utf-8')
        os.chmod(hook.AGENT_GH, 0o755)
        return log

    def reply(self, line=''):
        return ('Done.\n\n## Open items\n\n1. None\n' + line +
                '- Independent background work: 0 running\n' + PACE + FULL + '\n')

    def decide(self, reply, lines=None):
        data = {'last_assistant_message': reply}
        if lines is not None:
            data['transcript_path'] = transcript(lines)
        return decide(data, now=NOW)

    def test_unlisted_run_blocks_with_link_and_wait(self):
        log = self.fake()
        result = self.decide(self.reply())
        self.assertIn('waiting for a deployment approval', result['reason'])
        self.assertIn(INFRA_URL, result['reason'])
        self.assertIn('waiting 19 h', result['reason'])
        self.assertIn("reply's Open items section", result['reason'])
        calls = Path(log).read_text(encoding='utf-8').splitlines()
        self.assertEqual(sorted(c.split()[0] for c in calls), ['russetleaf-docs', 'russetleaf-infra'])
        self.assertIn('run list --status waiting', calls[0])

    def test_waiting_line_passes_and_is_not_an_action_item(self):
        self.fake()
        reply = self.reply(f'- Waiting approvals: russetleaf-infra apply run {INFRA_URL} (waiting 19 h)\n')
        self.assertIsNone(self.decide(reply))
        self.assertEqual(len(hook.action_items(reply)), 1)

    def test_run_as_an_action_item_passes(self):
        self.fake()
        reply = self.reply().replace('1. None', f'1. Approve russetleaf-infra apply run {INFRA_URL}.')
        self.assertIsNone(self.decide(reply))

    def test_open_items_file_decisions_section_checked(self):
        self.fake()
        listed = self.reply(f'- Waiting approvals: {INFRA_URL}\n')
        (self.state / 'open-items.md').write_text(
            '# Open items\n\n## Decisions\n\n1. Brief 300.\n\n## Hand-offs\n\n- ' + INFRA_URL + '\n',
            encoding='utf-8')
        result = self.decide(listed)
        self.assertIn('Decisions section of ~/.local/state/russetleaf/open-items.md', result['reason'])
        (self.state / 'open-items.md').write_text(
            '# Open items\n\n## Decisions\n\n1. Approve ' + INFRA_URL + ' (waiting 19 h).\n',
            encoding='utf-8')
        self.assertIsNone(self.decide(listed))

    def test_no_waiting_runs_pass(self):
        self.fake(infra='[]')
        self.assertIsNone(self.decide(self.reply()))

    def test_checked_even_when_the_open_items_section_is_missing(self):
        self.fake()
        result = self.decide('Done.')
        self.assertIn(hook.REASON, result['reason'])
        self.assertIn(INFRA_URL, result['reason'])

    def test_agent_only_turn_not_checked(self):
        log = self.fake()
        lines = [tagged('<task-notification>done</task-notification>', origin='task-notification')]
        self.assertIsNone(self.decide('', lines))
        self.assertFalse(os.path.exists(log))

    def test_failure_warns_and_never_blocks(self):
        self.fake(extra='echo "HTTP 403: Resource not accessible" >&2\nexit 1\n')
        result = self.decide(self.reply())
        self.assertNotIn('decision', result)
        self.assertIn('rl-agent-gh exited 1', result['systemMessage'])
        self.assertIn('HTTP 403', result['systemMessage'])

    def test_unrevoked_token_named_in_the_warning(self):
        self.fake(extra='exit 3\n')
        self.assertIn('report it to the operator', self.decide(self.reply())['systemMessage'])

    def test_bad_output_warns(self):
        self.fake(infra='not json')
        result = self.decide(self.reply())
        self.assertNotIn('decision', result)
        self.assertIn('russetleaf-infra: rl-agent-gh gave no JSON list', result['systemMessage'])

    def test_deadline_warns_and_stops_the_lookup(self):
        hook.WAITING_TIMEOUT = 0.5
        self.fake(extra='exec sleep 5\n')
        started = time.monotonic()
        result = self.decide(self.reply())
        self.assertLess(time.monotonic() - started, 3)
        self.assertNotIn('decision', result)
        self.assertIn('no answer within 0.5 s', result['systemMessage'])

    def test_not_installed_warns(self):
        result = self.decide(self.reply())
        self.assertNotIn('decision', result)
        self.assertIn('is not installed', result['systemMessage'])

    def test_no_clones_no_lookup_no_warning(self):
        hook.CLONE_ROOT = NO_CLONES
        self.assertIsNone(self.decide(self.reply()))

    def test_warning_kept_beside_a_block(self):
        self.fake(extra='exit 1\n')
        result = self.decide('Done.')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('rl-agent-gh exited 1', result['systemMessage'])

    def test_wait_text(self):
        self.assertEqual(hook.waited_text(45 * 60), 'waiting 45 min')
        self.assertEqual(hook.waited_text(19 * 3600 + 59), 'waiting 19 h')
        self.assertEqual(hook.waited_text(None), 'waiting since an unknown time')


def prompt(text, uuid=None, stamp=None):
    """The operator's prompt with the uuid and timestamp Claude Code records."""
    data = json.loads(tagged(text, 'human', 'human'))
    if uuid:
        data['uuid'] = uuid
    if stamp:
        data['timestamp'] = stamp
    return json.dumps(data)


TICK = tagged('Pace check (dispatcher tick):\n1. Compute the pace.', turn_origin='scheduled', meta=True)


class FakePopen:
    """A stand-in for subprocess.Popen that answers like the lookup and counts its calls."""
    calls = []

    def __init__(self, args, cwd=None, **_):
        FakePopen.calls.append((os.path.basename(cwd), args))
        self.repo = os.path.basename(cwd)
        self.returncode = 0

    def communicate(self, timeout=None):
        return (INFRA_JSON if self.repo == 'russetleaf-infra' else '[]'), ''


class WaitingOncePerPromptTest(unittest.TestCase):
    """The lookup runs at most once per operator message (the operator's answer "A as refined",
    2026-12-30); nothing is run: subprocess.Popen is replaced."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        for repo in ('russetleaf-docs', 'russetleaf-infra'):
            os.makedirs(os.path.join(self.root, repo, '.git'))
        self.saved = hook.CLONE_ROOT, hook.AGENT_GH
        hook.CLONE_ROOT = self.root
        hook.AGENT_GH = os.path.join(self.root, 'lookup')
        Path(hook.AGENT_GH).write_text('#!/bin/sh\nexit 99\n', encoding='utf-8')
        os.chmod(hook.AGENT_GH, 0o755)
        FakePopen.calls = []
        patcher = mock.patch.object(hook.subprocess, 'Popen', FakePopen)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cache = Path(hook.state_path(hook.WAITING_CACHE))
        self.cache.unlink(missing_ok=True)

    def tearDown(self):
        hook.CLONE_ROOT, hook.AGENT_GH = self.saved
        self.cache.unlink(missing_ok=True)

    def decide(self, path, now=NOW):
        return decide({'last_assistant_message': 'Done.', 'transcript_path': path}, now=now)

    def lookups(self):
        return len(FakePopen.calls) // 2  # one call per clone, two clones

    def write(self, path, lines):
        Path(path).write_text('\n'.join(lines) + '\n', encoding='utf-8')

    def test_first_stop_looks_up_and_saves(self):
        path = transcript([prompt('go', uuid='u-1')])
        result = self.decide(path)
        self.assertIn(INFRA_URL, result['reason'])
        self.assertEqual(self.lookups(), 1)
        saved = json.loads(self.cache.read_text(encoding='utf-8'))
        self.assertEqual(saved['key'], f'{path}#u-1')
        self.assertEqual(saved['runs'][0]['id'], INFRA_RUN)

    def test_bounce_reuses_the_result(self):
        lines = [prompt('go', uuid='u-1')]
        path = transcript(lines)
        self.decide(path)
        self.write(path, lines + [reply_entry('Done.'), HOOK_FEEDBACK])
        result = self.decide(path, now=NOW + 60)
        self.assertEqual(self.lookups(), 1)
        self.assertIn(INFRA_URL, result['reason'])

    def test_tick_reuses_the_result(self):
        lines = [prompt('go', uuid='u-1'), reply_entry('Done.')]
        path = transcript(lines)
        self.decide(path)
        self.write(path, lines + [TICK])
        result = self.decide(path, now=NOW + 600)
        self.assertEqual(self.lookups(), 1)
        self.assertIn(INFRA_URL, result['reason'])

    def test_new_operator_prompt_looks_up_again(self):
        lines = [prompt('go', uuid='u-1'), reply_entry('Done.'), TICK]
        path = transcript(lines)
        self.decide(path)
        self.write(path, lines + [reply_entry('Tick.'), prompt('next', uuid='u-2')])
        self.decide(path)
        self.assertEqual(self.lookups(), 2)
        self.assertEqual(json.loads(self.cache.read_text(encoding='utf-8'))['key'], f'{path}#u-2')

    def test_timestamp_keys_a_prompt_with_no_uuid(self):
        path = transcript([prompt('go', stamp='2026-12-30T15:00:00Z')])
        self.assertEqual(hook.prompt_key(path), f'{path}#2026-12-30T15:00:00Z')

    def test_reused_wait_measured_again(self):
        lines = [prompt('go', uuid='u-1')]
        path = transcript(lines)
        self.decide(path)
        self.write(path, lines + [reply_entry('Done.'), HOOK_FEEDBACK])
        result = self.decide(path, now=NOW + 2 * 3600)
        self.assertEqual(self.lookups(), 1)
        self.assertIn('waiting 21 h', result['reason'])

    def test_warnings_reused_too(self):
        lines = [prompt('go', uuid='u-1')]
        path = transcript(lines)
        os.remove(hook.AGENT_GH)
        self.assertIn('is not installed', self.decide(path)['systemMessage'])
        Path(hook.AGENT_GH).write_text('#!/bin/sh\nexit 99\n', encoding='utf-8')
        os.chmod(hook.AGENT_GH, 0o755)
        self.write(path, lines + [reply_entry('Done.'), HOOK_FEEDBACK])
        self.assertIn('is not installed', self.decide(path)['systemMessage'])
        self.assertEqual(len(FakePopen.calls), 0)

    def test_no_transcript_looks_up_every_time_and_saves_nothing(self):
        decide({'last_assistant_message': 'Done.'}, now=NOW)
        decide({'last_assistant_message': 'Done.'}, now=NOW)
        self.assertEqual(self.lookups(), 2)
        self.assertFalse(self.cache.exists())

    def test_unreadable_cache_looks_up_again(self):
        path = transcript([prompt('go', uuid='u-1')])
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        self.cache.write_text('not json', encoding='utf-8')
        self.decide(path)
        self.assertEqual(self.lookups(), 1)


# The incident of 2026-12-30, at NOW: the week 2 points ahead of its line, the five-hour window
# 15% used against its line of 9% with an hour left, so the pace holds; the hold lifts when the
# line comes within 5 points, at NOW + 1350 s (18:42:30 New York), and the deadline is 5 minutes
# later, 18:47:30.
LIFT = NOW + 1350
RESUME = 'Nothing will wake this session'


class ResumeScheduledTest(unittest.TestCase):
    """Nothing ends with no way back (the operator's order, decision log, 2026-12-30)."""

    def setUp(self):
        self.dir = Path(STATE_HOME) / 'russetleaf'
        self.dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for name in ('usage.json', 'usage-history.json', 'usage-threshold', 'presence-override',
                     'independent-work.md'):
            (self.dir / name).unlink(missing_ok=True)

    def save(self, five=15.0, seven=52.0, saved=NOW - 60):
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': five, 'five_hour_resets_at': RESET,
            'seven_day_used_percentage': seven, 'seven_day_resets_at': SEVEN_RESET,
            'saved_at': saved}), encoding='utf-8')

    def decide(self, lines, reply=None):
        return decide({'last_assistant_message': floor_reply(0) if reply is None else reply,
                            'transcript_path': transcript(lines)}, now=NOW)

    def blocked(self, lines, reply=None):
        result = self.decide(lines, reply)
        self.assertIsNotNone(result)
        self.assertIn(RESUME, result['reason'])
        return result['reason']

    def test_the_hold_lifts_when_the_line_comes_within_the_slack(self):
        self.save()
        record = hook.usage.load()
        self.assertIn('ahead of its line', hook.usage.pace_plan(record, [], NOW)['hold'])
        self.assertEqual(hook.usage.hold_lifts_at(record, [], NOW), LIFT)

    def test_the_incident_blocks_with_the_deadline_and_the_remedy(self):
        self.save()
        reason = self.blocked([OPERATOR])
        self.assertIn('no resume is scheduled for 2026-12-28 18:47 New York or earlier', reason)
        self.assertIn('the pace holds, and lifts or must be checked again by about 18:42 New York', reason)
        self.assertIn('one-shot CronCreate job (recurring false) for 2026-12-28 18:47 New York, cron '
                      '"47 18 28 12 *"', reason)
        self.assertIn('"' + hook.RESUME_PROMPT + '"', reason)
        self.assertIn('or start background agents now if the pace allows', reason)

    def test_one_shot_cron_by_the_deadline_passes(self):
        self.save()
        for cron in ('45 18 28 12 *', '47 18 28 12 *', '25 18 28 12 *'):
            self.assertIsNone(self.decide(cron_create(cron, when=NOW - 30) + [OPERATOR]), cron)

    def test_one_shot_cron_after_the_deadline_blocks(self):
        self.save()
        reason = self.blocked(cron_create('55 18 28 12 *', when=NOW - 30) + [OPERATOR])
        self.assertIn('The resume scheduled for 2026-12-28 18:55 New York is after that', reason)

    def test_cron_deleted_blocks(self):
        self.save()
        self.blocked(cron_create('45 18 28 12 *', when=NOW - 30) + cron_delete() + [OPERATOR])

    def test_failed_cron_create_blocks(self):
        self.save()
        lines = [tool_call('cx', 'CronCreate', {'cron': '45 18 28 12 *', 'prompt': 'x', 'recurring': False}),
                 tool_result('cx', 'Error: too many jobs', error=True)]
        self.blocked(lines + [OPERATOR])

    def test_one_shot_whose_time_passed_blocks(self):
        self.save()
        self.blocked(cron_create('10 18 28 12 *', when=NOW - 3600) + [OPERATOR])
        # The result's nextFireAt, when given, is the fire time.
        self.blocked(cron_create('45 18 28 12 *', when=NOW - 3600, next_fire=NOW - 60) + [OPERATOR])

    def test_one_shot_fired_by_a_scheduled_turn_blocks(self):
        self.save()
        fired = tagged('Pace check: resume', turn_origin='scheduled', meta=True)
        self.blocked(cron_create('45 18 28 12 *', when=NOW - 30) + [fired, reply_entry('Resumed.'), OPERATOR])
        # Another job's tick does not fire it.
        self.assertIsNone(self.decide(cron_create('45 18 28 12 *', when=NOW - 30) + [TICK, OPERATOR]))

    def test_next_fire_from_the_result_is_used(self):
        self.save()
        self.assertIsNone(self.decide(cron_create('garbage', when=NOW - 30, next_fire=NOW + 600) + [OPERATOR]))
        self.blocked(cron_create('45 18 28 12 *', when=NOW - 30, next_fire=NOW + 3600) + [OPERATOR])

    def test_recurring_cron_passes(self):
        self.save()
        lines = cron_create('3,13,23,33,43,53 * * * *', job='2544b767', recurring=True, when=NOW - 600)
        self.assertIsNone(self.decide(lines + [OPERATOR]))

    def test_recurring_cron_expired_or_too_rare_blocks(self):
        self.save()
        old = cron_create('*/10 * * * *', job='2544b767', recurring=True, when=NOW - 31 * 86400)
        self.blocked(old + [OPERATOR])
        daily = cron_create('0 9 * * *', job='2544b768', recurring=True, when=NOW - 600)
        self.blocked(daily + [OPERATOR])

    def test_schedule_wakeup(self):
        self.save()
        self.assertIsNone(self.decide(wakeup(1200, NOW - 60) + [OPERATOR]))
        self.blocked(wakeup(600, NOW - 3600) + [OPERATOR])
        self.blocked(wakeup(1200, NOW - 60) + wakeup(0, NOW - 30, stop=True, call_id='w2') + [OPERATOR])
        # The delay is clamped to an hour: due 19:19, after the deadline.
        self.blocked(wakeup(7200, NOW - 60) + [OPERATOR])

    def test_running_agent_passes(self):
        self.save()
        self.assertIsNone(self.decide([launch(AGENTS[0]), OPERATOR]))
        # A watcher's end wakes the session too, though it is not counted against the floor.
        watcher = [agent_call(AGENTS[1], 'general-purpose', 'Watch CI on #900'), launch(AGENTS[1])]
        self.assertIsNone(self.decide(watcher + [OPERATOR]))
        self.blocked([launch(AGENTS[0]), notification(AGENTS[0]), OPERATOR])

    def test_background_shell(self):
        self.save()
        self.assertIsNone(self.decide(shell_launch() + [OPERATOR]))
        self.blocked(shell_launch() + [shell_note(), OPERATOR])
        self.blocked(shell_launch() + [shell_note(status='failed'), OPERATOR])
        self.assertIsNone(self.decide(shell_launch() + [shell_note(status='running'), OPERATOR]))
        stopped = [tool_call('k1', 'TaskStop', {'task_id': 'bl0bjrrw5'}),
                   tool_result('k1', '{"message":"Successfully stopped task: bl0bjrrw5 (sleep 600)"}')]
        self.blocked(shell_launch() + stopped + [OPERATOR])
        # A notice absorbed mid-turn is recorded only as a queue-operation entry.
        queued = json.dumps({'type': 'queue-operation', 'operation': 'remove', 'reason': 'absorbed_mid_turn',
                             'content': '<task-notification>\n<task-id>bl0bjrrw5</task-id>\n'
                                        '<status>completed</status>\n</task-notification>'})
        self.blocked(shell_launch() + [queued, OPERATOR])

    def test_floor_above_zero_blocks_with_30_minutes(self):
        self.save(five=10.0, seven=45.0)  # a floor of 11
        reason = self.blocked([OPERATOR])
        self.assertIn('behind the pace', reason)
        self.assertIn('no resume is scheduled for 2026-12-28 18:50 New York or earlier', reason)
        self.assertIn('the pace allows agents now: floor 11, ceiling 15', reason)
        self.assertIn('cron "50 18 28 12 *"', reason)

    def test_floor_zero_without_a_hold_blocks_with_30_minutes(self):
        self.save(five=5.0, seven=55.0)  # the week ahead: floor 0, ceiling 4, no hold
        self.assertIn('2026-12-28 18:50 New York or earlier', self.blocked([OPERATOR]))

    def test_scanner_list_relaxes_the_deadline_to_60_minutes(self):
        self.save(five=10.0, seven=45.0)
        work_list(0, run='2026-12-28 18:05')
        reply = floor_reply(0)
        reason = self.blocked([OPERATOR], reply)
        self.assertNotIn('behind the pace', reason)
        self.assertIn('2026-12-28 19:20 New York or earlier', reason)
        self.assertIn('a rescan within 60 minutes', reason)
        self.assertIsNone(self.decide(cron_create('15 19 28 12 *', when=NOW - 30) + [OPERATOR], reply))

    def test_scanner_list_relaxes_the_deadline_on_an_agent_only_turn(self):
        # The list alone is the escape on every turn (I1-161 as changed, 2027-01-02).
        self.save(five=10.0, seven=45.0)
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        work_list(0, run='2026-12-28 18:05')
        reason = self.blocked(lines, '')
        self.assertIn('2026-12-28 19:20 New York or earlier', reason)
        self.assertIn('a rescan within 60 minutes', reason)
        self.assertIsNone(self.decide(cron_create('15 19 28 12 *', when=NOW - 30) + lines, ''))
        # Without the list, a fresh line relaxes nothing, on an operator turn either.
        (self.dir / 'independent-work.md').unlink()
        self.assertIn('2026-12-28 18:50 New York or earlier',
                      self.blocked(cron_create('15 19 28 12 *', when=NOW - 30) + [OPERATOR],
                                   floor_reply(0, SCANNER_LINE)))

    def test_suggested_minute_avoids_the_half_hour(self):
        self.assertEqual(hook.resume_minute(NOW + 600, NOW), NOW + 600 - 60)  # 18:30 becomes 18:29
        self.assertEqual(hook.resume_minute(NOW + 630, NOW), NOW + 600 - 60)
        self.assertEqual(hook.resume_minute(NOW + 660, NOW), NOW + 660)

    def test_away_is_no_exception(self):
        self.save()
        (self.dir / 'presence-override').write_text(json.dumps({'mode': 'away', 'until': None, 'set_at': NOW}),
                                                    encoding='utf-8')
        self.blocked([OPERATOR])

    def test_stale_or_missing_usage_never_blocks(self):
        self.assertIsNone(self.decide([OPERATOR]))
        self.save(saved=NOW - 6 * 3600 - 1)
        self.assertIsNone(self.decide([OPERATOR]))
        (self.dir / 'usage.json').write_text('not json', encoding='utf-8')
        self.assertIsNone(self.decide([OPERATOR]))

    def test_unreadable_or_missing_transcript_never_blocks(self):
        self.save()
        self.assertIsNone(decide({'last_assistant_message': floor_reply(0)}, now=NOW))
        self.assertIsNone(decide({'last_assistant_message': floor_reply(0),
                                       'transcript_path': '/nonexistent/t.jsonl'}, now=NOW))

    def test_an_error_never_blocks(self):
        self.save()
        with mock.patch.object(hook, 'wake_sources', side_effect=RuntimeError('boom')):
            self.assertIsNone(self.decide([OPERATOR]))

    def test_never_blocks_twice_in_a_row(self):
        self.save()
        self.assertIsNone(decide({'stop_hook_active': True, 'last_assistant_message': floor_reply(0),
                                       'transcript_path': transcript([OPERATOR])}, now=NOW))

    def test_stop_due_and_not_recorded_keeps_the_stop_rule(self):
        self.save(five=95.0)
        reason = self.decide([OPERATOR])['reason']
        self.assertIn('calls for the stop', reason)
        self.assertNotIn(RESUME, reason)

    def test_agent_only_turn_still_checked(self):
        self.save()
        lines = [OPERATOR, reply_entry('x' + END), DONE_NOTE]
        for reply in ('Merged.', ''):
            self.assertIn(RESUME, decide({'last_assistant_message': reply,
                                               'transcript_path': transcript(lines)}, now=NOW)['reason'])
        self.assertIn(RESUME, decide({'transcript_path': transcript(lines)}, now=NOW)['reason'])

    def test_unparseable_cron_passes(self):
        self.save()
        for cron in ('every day at noon', '0 12 * JAN *', '60 * * * *', '* * *', '0 12 ? * *'):
            self.assertIsNone(self.decide(cron_create(cron, when=NOW - 30) + [OPERATOR]), cron)

    def test_one_shot_fired_by_its_system_entry_blocks(self):
        self.save()
        fired = json.dumps({'type': 'system', 'subtype': 'scheduled_task_fire', 'taskId': '2f76259b',
                            'content': 'Running scheduled task (Dec 28 6:45pm)'})
        self.blocked(cron_create('45 18 28 12 *', when=NOW - 30) + [fired, OPERATOR])

    def test_running_monitor_passes_until_it_ends(self):
        self.save()
        self.assertIsNone(self.decide(monitor_start(when=NOW - 60) + [OPERATOR]))
        # Its timeout has passed, its expiry notice came (queued or not), or TaskStop stopped it.
        self.blocked(monitor_start(when=NOW - 600) + [OPERATOR])
        self.blocked(monitor_start(when=NOW - 60) + [monitor_expired(), OPERATOR])
        self.blocked(monitor_start(when=NOW - 60) + [monitor_expired(queued=True), OPERATOR])
        stopped = [tool_call('k2', 'TaskStop', {'task_id': 'blvot0kc5'}),
                   tool_result('k2', '{"message":"Successfully stopped task: blvot0kc5 (until false)"}')]
        self.blocked(monitor_start(when=NOW - 60) + stopped + [OPERATOR])
        # A persistent monitor runs until it ends; without toolUseResult, the text's "expires in 5m".
        self.assertIsNone(self.decide(monitor_start(when=NOW - 3600, persistent=True) + [OPERATOR]))
        self.assertIsNone(self.decide(monitor_start(when=NOW - 60, details=False) + [OPERATOR]))
        self.blocked(monitor_start(when=NOW - 600, details=False) + [OPERATOR])

    def test_scanner_line_does_not_push_back_the_restart(self):
        # A stop recorded, the five-hour window resetting at 18:30: the restart at 18:31 sets a
        # deadline of 18:36, which a scanner run that found nothing does not move to 19:20.
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': 95.0, 'five_hour_resets_at': NOW + 600,
            'seven_day_used_percentage': 52.0, 'seven_day_resets_at': SEVEN_RESET, 'saved_at': NOW - 60}),
            encoding='utf-8')
        work_list(0, run='2026-12-28 18:05')
        reply = floor_reply(0, '- Agents stopped at threshold: none running.\n')
        reason = self.blocked([OPERATOR], reply)
        self.assertIn('2026-12-28 18:36 New York or earlier', reason)
        self.assertNotIn('rescan', reason)


class TranscriptScanTest(unittest.TestCase):
    """The shared, incremental reading of the transcript and the readers that read from its end
    (review of #1120: the hook took 10.5 s of its 10 on a 381 MB transcript)."""

    def setUp(self):
        self.saved = hook.SCAN_BUDGET, hook.SCAN_CHECK
        hook.SCAN_MEMO.clear()

    def tearDown(self):
        hook.SCAN_BUDGET, hook.SCAN_CHECK = self.saved
        hook.SCAN_MEMO.clear()

    def append(self, path, lines):
        with open(path, 'a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')

    def test_a_later_stop_reads_only_the_lines_appended(self):
        path = transcript([launch(a) for a in AGENTS[:3]] + [notification(AGENTS[0])])
        self.assertEqual(hook.running_agents(path), set(AGENTS[1:3]))
        self.append(path, [notification(AGENTS[1]), launch(AGENTS[3])])
        hook.SCAN_MEMO.clear()
        with mock.patch.object(hook.json, 'loads', wraps=json.loads) as loads:
            self.assertEqual(hook.running_agents(path), {AGENTS[2], AGENTS[3]})
        self.assertEqual(loads.call_count, 3)  # the saved scan, then the two lines appended

    def test_a_changed_prefix_is_read_again_from_the_start(self):
        path = transcript([launch(a) for a in AGENTS[:3]])
        self.assertEqual(hook.running_agents(path), set(AGENTS[:3]))
        Path(path).write_text('\n'.join([launch(AGENTS[5])] * 4) + '\n', encoding='utf-8')
        hook.SCAN_MEMO.clear()
        self.assertEqual(hook.running_agents(path), {AGENTS[5]})

    def test_a_line_still_being_written_waits(self):
        path = transcript([launch(AGENTS[0])])
        with open(path, 'a', encoding='utf-8') as f:
            f.write(notification(AGENTS[0])[:-5])
        self.assertEqual(hook.running_agents(path), {AGENTS[0]})
        with open(path, 'a', encoding='utf-8') as f:
            f.write(notification(AGENTS[0])[-5:] + '\n')
        hook.SCAN_MEMO.clear()
        self.assertEqual(hook.running_agents(path), set())

    def test_an_unreadable_saved_scan_is_read_again(self):
        path = transcript([launch(AGENTS[0])])
        hook.running_agents(path)
        Path(hook.scan_file(path)).write_text('not json', encoding='utf-8')
        hook.SCAN_MEMO.clear()
        self.assertEqual(hook.running_agents(path), {AGENTS[0]})

    def test_the_budget_stops_the_pass_and_the_next_stop_goes_on(self):
        hook.SCAN_BUDGET, hook.SCAN_CHECK = -1, 2
        path = transcript([launch(a) for a in AGENTS[:7]] + [notification(AGENTS[0])])
        results = []
        for _ in range(10):
            hook.SCAN_MEMO.clear()
            results.append(hook.running_agents(path))
            if results[-1] is not None:
                break
        self.assertIsNone(results[0])
        self.assertEqual(results[-1], set(AGENTS[1:7]))

    def test_the_turn_is_read_from_the_end(self):
        # 2,000 earlier replies; the readers of the last turn parse only the lines back to the
        # last operator prompt and the reply before it.
        old = [reply_entry(f'old {n}') for n in range(2000)]
        path = transcript(old + [OPERATOR, reply_entry('Done.')])
        with mock.patch.object(hook.json, 'loads', wraps=json.loads) as loads:
            self.assertEqual(hook.read_turn(path), ('Done.', []))
            self.assertFalse(hook.agent_turn(path))
            self.assertIsNone(hook.prompt_key(path))  # the operator's prompt has no uuid or timestamp
        self.assertLess(loads.call_count, 10)

    def test_backward_readers_match_the_forward_rules(self):
        for lines, kinds in (([OPERATOR, reply_entry('x'), DONE_NOTE], ['agent']),
                             ([reply_entry('x'), OPERATOR, DONE_NOTE], ['operator', 'agent']),
                             ([OPERATOR, DONE_NOTE, reply_entry('x')], ['operator', 'agent']),
                             ([OPERATOR, reply_entry('x'), DONE_NOTE, HANDBACK, reply_entry('y')],
                              ['agent', 'agent']),
                             ([], [])):
            self.assertEqual(hook.turn_inputs(transcript(lines) if lines else transcript([''])), kinds, lines)

    def test_blocks_split_lines_correctly(self):
        lines = [json.dumps({'type': 'user', 'n': n, 'pad': 'x' * (n % 7)}) for n in range(300)]
        path = transcript(lines)
        got = [json.loads(line)['n'] for line in hook.reverse_lines(path, block=97)]
        self.assertEqual(got, list(range(299, -1, -1)))


class CronNextTest(unittest.TestCase):
    """The cron parser reads New York local time, as CronCreate does."""

    def ny(self, seconds):
        return hook.usage.ny_time(seconds, with_date=True)

    def test_pinned_one_shot(self):
        self.assertEqual(self.ny(hook.cron_next('1 17 31 12 *', NOW)), '2026-12-31 17:01')
        self.assertEqual(self.ny(hook.cron_next('21 23 28 12 *', NOW)), '2026-12-28 23:21')

    def test_steps_lists_and_ranges(self):
        self.assertEqual(self.ny(hook.cron_next('*/15 * * * *', NOW)), '2026-12-28 18:30')
        self.assertEqual(self.ny(hook.cron_next('3,13,23,33,43,53 * * * *', NOW)), '2026-12-28 18:23')
        self.assertEqual(self.ny(hook.cron_next('0 9-17/4 * * *', NOW)), '2026-12-29 09:00')
        self.assertEqual(self.ny(hook.cron_next('5/20 * * * *', NOW)), '2026-12-28 18:25')

    def test_days_of_the_week(self):
        # NOW is Monday 2026-12-28; Sunday is 0 or 7.
        self.assertEqual(self.ny(hook.cron_next('30 8 * * 0', NOW)), '2027-01-03 08:30')
        self.assertEqual(self.ny(hook.cron_next('30 8 * * 7', NOW)), '2027-01-03 08:30')
        self.assertEqual(self.ny(hook.cron_next('0 9 * * 1-5', NOW)), '2026-12-29 09:00')
        # Day of the month and day of the week both restricted: either matches.
        self.assertEqual(self.ny(hook.cron_next('0 12 1 * 1', NOW)), '2027-01-01 12:00')

    def test_daylight_saving_time(self):
        # 2027-03-14: 02:00 EST jumps to 03:00 EDT. A time in the skipped hour is read an hour
        # later, and the day's times are in order of the instant.
        before = hook.cron_next('0 0 14 3 *', NOW)  # midnight that day
        self.assertEqual(self.ny(hook.cron_next('30 2 14 3 *', before)), '2027-03-14 03:30')
        self.assertEqual(self.ny(hook.cron_next('0,30 2,3 14 3 *', before)), '2027-03-14 03:00')
        # From 01:00 EST, the first of 02:00 (read 03:00 EDT), 02:30, 03:00 and 03:30 is two hours
        # after midnight, at 03:00 EDT.
        self.assertEqual(hook.cron_next('0,30 2,3 14 3 *', before + 3600) - before, 2 * 3600)
        # 2027-11-07: 01:30 happens twice; the first, in EDT, is the one read.
        first = hook.cron_next('30 1 7 11 *', NOW)
        self.assertEqual(time.strftime('%H:%M', time.gmtime(first)), '05:30')

    def test_strictly_after(self):
        self.assertEqual(hook.cron_next('20 18 28 12 *', NOW - 1), NOW)
        self.assertEqual(self.ny(hook.cron_next('20 18 28 12 *', NOW)), '2027-12-28 18:20')

    def test_unparseable_gives_none(self):
        for cron in ('', 'x', '* * * *', '60 * * * *', '0 24 * * *', '0 12 * JAN *', '*/0 * * * *',
                     '0 12 31 2 *', None):
            self.assertIsNone(hook.cron_next(cron, NOW), cron)


class BudgetReviewTest(unittest.TestCase):
    """The monthly budget review is the first open item from the month's first working day until
    it is recorded as done (the operator's rule, decision log, 2027-01-01)."""

    ZONE = __import__('first_working_day').ZONE  # New York

    def setUp(self):
        self.patch = mock.patch.object(hook, 'budget_review_due', REAL_BUDGET_REVIEW_DUE)
        self.patch.start()
        self.state = os.path.join(STATE_HOME, 'russetleaf')
        os.makedirs(self.state, exist_ok=True)
        for name in ('budget-review-done', 'open-items.md'):
            path = os.path.join(self.state, name)
            if os.path.exists(path):
                os.remove(path)

    def tearDown(self):
        self.patch.stop()
        for name in ('budget-review-done', 'open-items.md'):
            path = os.path.join(self.state, name)
            if os.path.exists(path):
                os.remove(path)

    def at(self, month, day):
        from datetime import datetime
        return datetime(2027, month, day, 9, tzinfo=self.ZONE).timestamp()

    def section(self, items):
        return ('Done.\n\n## Open items\n\n' + items +
                '\n- Independent background work: 10 running\n' + PACE + FULL + '\n\nReply: **next**')

    def write(self, name, text):
        with open(os.path.join(self.state, name), 'w', encoding='utf-8') as f:
            f.write(text)

    def test_not_due_before_the_first_working_day(self):
        reply = self.section('1. Decision 5.6 decision 6.')
        self.assertIsNone(decide({'last_assistant_message': reply}, now=self.at(1, 2)))

    def test_due_and_not_first_is_sent_back(self):
        reply = self.section('1. Decision 5.6 decision 6.\n2. Monthly budget review (January 2027)')
        result = decide({'last_assistant_message': reply}, now=self.at(1, 4))
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Monthly budget review (January 2027)', result['reason'])
        self.assertIn("reply's Open items", result['reason'])

    def test_due_and_first_passes(self):
        reply = self.section('1. Monthly budget review (January 2027): the two budgets.\n2. Decision 5.6.')
        self.assertIsNone(decide({'last_assistant_message': reply}, now=self.at(1, 4)))

    def test_other_wording_is_sent_back(self):
        reply = self.section('1. Budget review for January 2027')
        result = decide({'last_assistant_message': reply}, now=self.at(1, 4))
        self.assertEqual(result['decision'], 'block')
        self.assertIn('recorded done only when the operator says so', result['reason'])
        self.assertNotIn('--record-done', result['reason'])

    def test_wrong_month_is_sent_back(self):
        reply = self.section('1. Monthly budget review (December 2026)')
        result = decide({'last_assistant_message': reply}, now=self.at(1, 5))
        self.assertEqual(result['decision'], 'block')

    def test_recorded_month_ends_the_rule(self):
        self.write('budget-review-done', '2027-01\n')
        reply = self.section('1. Decision 5.6 decision 6.')
        self.assertIsNone(decide({'last_assistant_message': reply}, now=self.at(1, 20)))
        result = decide({'last_assistant_message': reply}, now=self.at(2, 1))
        self.assertEqual(result['decision'], 'block')
        self.assertIn('February 2027', result['reason'])

    def test_open_items_file_must_list_it_first(self):
        self.write('open-items.md', '# Open items\n\n## Decisions\n\n1. Decision 5.6 decision 6.\n'
                                    '2. Monthly budget review (January 2027)\n\n## Open items\n')
        reply = self.section('1. Monthly budget review (January 2027)')
        result = decide({'last_assistant_message': reply}, now=self.at(1, 4))
        self.assertEqual(result['decision'], 'block')
        self.assertIn('open-items.md', result['reason'])
        self.write('open-items.md', '# Open items\n\n## Decisions\n\n1. Monthly budget review (January '
                                    '2027)\n2. Decision 5.6 decision 6.\n')
        self.assertIsNone(decide({'last_assistant_message': reply}, now=self.at(1, 4)))

    def test_agent_only_turn_is_not_asked(self):
        self.assertEqual(hook.budget_problems(self.section('1. None'), self.at(1, 2), None), [])

    def test_the_one_line_names_it_as_next(self):
        line = ('Done.\n\nOpen items: 3 decisions, 0 approvals waiting - next: {first}\n'
                'Full list: [open-items.md](https://github.com/russetleaf/russetleaf-agent-state/blob/main/'
                'open-items.md)')
        self.assertEqual(hook.budget_problems(line.format(first='Monthly budget review (January 2027)'),
                                              self.at(1, 4), None), [])
        problems = hook.budget_problems(line.format(first='R46 rating'), self.at(1, 4), None)
        self.assertEqual(len(problems), 1)
        self.assertIn("reply's Open items", problems[0].short)

    def test_missing_module_fails_open(self):
        with mock.patch.object(hook, 'first_working_day', None):
            self.assertIsNone(hook.budget_review_due(self.at(1, 4)))


# Quiet-interface decisions 1 to 3 (the operator's answers, 2026-12-31).
ONE = ('Done.\n\nOpen items: 3 decisions, 0 approvals waiting - next: R46 rating\n'
       'Full list: [open-items.md](https://github.com/russetleaf/russetleaf-agent-state/blob/main/open-items.md)')
STATE = Path(STATE_HOME) / 'russetleaf'


def save_usage(five=10.0, seven=45.0):
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / 'usage.json').write_text(json.dumps({
        'five_hour_used_percentage': five, 'five_hour_resets_at': RESET, 'seven_day_used_percentage': seven,
        'seven_day_resets_at': SEVEN_RESET, 'saved_at': NOW - 60}), encoding='utf-8')


def clear_state(*names):
    for name in names:
        (STATE / name).unlink(missing_ok=True)


class ShortReasonTest(unittest.TestCase):
    """Every reason goes back as one line with its figures; the full text goes to hook-reason.md."""

    def tearDown(self):
        clear_state('usage.json', 'independent-work.md')

    def test_every_fixed_reason_has_a_one_line_short_form(self):
        reasons = [value for value in vars(hook).values() if isinstance(value, hook.Reason)]
        self.assertGreater(len(reasons), 10)
        for reason in reasons:
            self.assertTrue(reason.short and '\n' not in reason.short, reason.short)
            self.assertLess(len(reason.short), len(reason), reason.short)

    def test_block_gives_one_line_each_and_writes_the_full_text(self):
        result = hook.block([hook.SSH_REASON, hook.NEXT_REASON], NOW)
        self.assertEqual(result['reason'].split('\n'), [
            hook.SSH_REASON.short, hook.NEXT_REASON.short + ' (full text: ~/.local/state/russetleaf/hook-reason.md)'])
        text = REASON_PATH.read_text(encoding='utf-8')
        self.assertTrue(text.startswith('# Stop hook reasons, 2026-12-28 18:20 New York\n\n'))
        self.assertIn(hook.SSH_REASON + '\n\n' + hook.NEXT_REASON, text)
        self.assertIsNone(hook.block([], NOW))

    def test_floor_short_line_has_the_figures_and_the_order(self):
        save_usage()
        work_list(12)
        lines = [launch(a) for a in FLOOR_AGENTS[:2]] + [OPERATOR]
        result = decide({'last_assistant_message': floor_reply(2), 'transcript_path': transcript(lines)}, now=NOW)
        self.assertEqual(result['short'].split(' (full text')[0],
                         'Pace: floor 11, running 2 - start 9 from independent-work.md (scanner list 1 min old, '
                         '12 queued); escape: ' + hook.ESCAPE_LIST + '.')
        self.assertIn('floor of 11 substantive agents running', result['reason'])


CONSOLE_ID = '11111111-2222-3333-4444-555555555555'


class ConsoleSessionTest(unittest.TestCase):
    """Inside rl-console, replies carry no Open items, background or Pace line; outside it, the
    one line stands (quiet-interface decision 2, changed by the operator on 2027-01-02)."""

    NAMES = ('console-session', 'open-items-last.json', 'open-items.md', 'usage.json',
             'independent-work.md', 'budget-review-done')

    def setUp(self):
        STATE.mkdir(parents=True, exist_ok=True)
        clear_state(*self.NAMES)
        self.path = transcript(TEN + [OPERATOR])
        # The launcher's variable (the console-session risk decision, C, 2027-01-02).
        patcher = mock.patch.dict(os.environ, {hook.CONSOLE_ENV: '1'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        clear_state(*self.NAMES)

    def console(self, session=CONSOLE_ID, test=0):
        (STATE / 'console-session').write_text(f'{session}\ntest={test}\n', encoding='utf-8')

    def decide(self, reply, session=CONSOLE_ID, lines=None):
        data = {'last_assistant_message': reply, 'transcript_path': transcript(lines) if lines else self.path,
                'session_id': session}
        return decide(data, now=NOW)

    def test_console_session_is_read_from_the_file(self):
        self.assertFalse(hook.console_session({'session_id': CONSOLE_ID}))
        self.console()
        self.assertTrue(hook.console_session({'session_id': CONSOLE_ID}))
        self.assertFalse(hook.console_session({'session_id': 'another'}))
        self.assertFalse(hook.console_session({}))
        self.console(test=1)
        self.assertTrue(hook.console_session({'session_id': CONSOLE_ID}))

    def test_a_console_reply_needs_no_open_items(self):
        self.console()
        self.assertIsNone(self.decide('Done.'))

    # The console-session risk decision, C (2027-01-02): the match and the variable, both.
    def test_the_name_is_fixed_for_the_launcher(self):
        self.assertEqual(hook.CONSOLE_ENV, 'RL_CONSOLE')

    def test_the_match_and_the_variable_make_a_console_session(self):
        self.console()
        self.assertEqual(hook.console_state({'session_id': CONSOLE_ID}), 'console')
        self.assertTrue(hook.console_session({'session_id': CONSOLE_ID}))
        self.assertIsNone(self.decide('Done.'))

    def test_the_match_without_the_variable_keeps_the_lines(self):
        self.console()
        for value in (None, '', '0', 'true', ' 1'):
            env = {} if value is None else {hook.CONSOLE_ENV: value}
            with mock.patch.dict(os.environ, env):
                if value is None:
                    os.environ.pop(hook.CONSOLE_ENV, None)
                self.assertIsNone(hook.console_state({'session_id': CONSOLE_ID}), value)
                self.assertFalse(hook.console_session({'session_id': CONSOLE_ID}), value)
                result = self.decide('Done.')
            self.assertEqual(result['decision'], 'block', value)
            self.assertIn('Open items', result['short'], value)
            self.assertNotIn('systemMessage', result, value)

    def test_the_variable_without_the_match_keeps_the_lines_and_says_so(self):
        for file in (None, 'another-session\ntest=0\n', '\n'):
            clear_state('console-session')
            if file is not None:
                (STATE / 'console-session').write_text(file, encoding='utf-8')
            self.assertEqual(hook.console_state({'session_id': CONSOLE_ID}), 'ignored', file)
            result = self.decide('Done.')
            self.assertEqual(result['decision'], 'block', file)
            self.assertIn('Open items', result['short'], file)
            self.assertEqual(result['systemMessage'].split('\n')[0], hook.CONSOLE_IGNORED, file)
        self.console()
        self.assertEqual(hook.console_state({}), 'ignored')

    def test_without_the_usage_module_the_variable_is_ignored(self):
        self.console()
        with mock.patch.object(hook, 'usage', None):
            self.assertEqual(hook.console_state({'session_id': CONSOLE_ID}), 'ignored')
            self.assertFalse(hook.console_session({'session_id': CONSOLE_ID}))

    def test_a_reply_outside_the_console_keeps_the_open_items(self):
        self.console()
        result = self.decide('Done.', session='another')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Open items', result['short'])
        (STATE / 'console-session').unlink()
        self.assertEqual(self.decide('Done.')['decision'], 'block')

    def test_an_unreadable_console_file_keeps_the_open_items(self):
        """A console-session file that exists but cannot be read fails closed: the session is
        not the console's, so the Open items line is still asked for."""
        path = STATE / 'console-session'
        path.write_bytes(CONSOLE_ID.encode() + b'\n\xff\xfe test=0\n\xff')
        self.assertFalse(hook.console_session({'session_id': CONSOLE_ID}))
        self.assertIn('Open items', self.decide('Done.')['short'])
        if os.geteuid() == 0:
            return  # root reads a file of mode 000, so the permission case cannot be tested
        self.console()
        path.chmod(0)  # tearDown removes it; unlinking needs only the folder's permissions
        self.assertFalse(hook.console_session({'session_id': CONSOLE_ID}))
        result = self.decide('Done.')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Open items', result['short'])

    def test_the_floor_still_holds_in_the_console(self):
        self.console()
        save_usage()
        result = self.decide('Done.', lines=[launch(a) for a in FLOOR_AGENTS[:2]] + [OPERATOR])
        self.assertIn('behind the pace', result['reason'])
        work_list(0, run='2026-12-28 18:05')
        self.assertIsNone(self.decide('Done.', lines=[launch(a) for a in FLOOR_AGENTS[:2]] + [OPERATOR]))

    def test_the_brief_form_still_holds_in_the_console(self):
        self.console()
        result = self.decide(GOOD_BRIEF.replace(REC_PART, ''))
        self.assertIn('fixed form', result['reason'])

    def test_budget_review_checks_only_the_file_in_the_console(self):
        self.console()
        from datetime import datetime
        when = datetime(2027, 1, 4, 9, tzinfo=__import__('first_working_day').ZONE).timestamp()
        with mock.patch.object(hook, 'budget_review_due', REAL_BUDGET_REVIEW_DUE):
            self.assertEqual(hook.budget_problems('Done.', when, None, in_reply=False), [])
            decisions = '## Decisions\n\n1. Decision 5.6.\n2. Monthly budget review (January 2027)\n'
            problems = hook.budget_problems('Done.', when, decisions, in_reply=False)
            self.assertEqual(len(problems), 1)
            self.assertIn('open-items.md', problems[0])
            self.assertNotIn("of the reply's Open items", problems[0].short)


class OneLineTest(unittest.TestCase):
    """One Open items line on every reply; the full section on a sitting's first reply and when
    the first three items, the waiting runs or the floor changed (decision 2, B)."""

    NAMES = ('open-items-last.json', 'open-items.md', 'presence-override', 'waiting-runs.json')

    def setUp(self):
        STATE.mkdir(parents=True, exist_ok=True)
        self.path = transcript(TEN + [OPERATOR])
        clear_state(*self.NAMES)

    def tearDown(self):
        clear_state(*self.NAMES)

    def decide(self, reply, now=NOW, path=None):
        return decide({'last_assistant_message': reply, 'transcript_path': path or self.path}, now=now)

    def items(self, first):
        (STATE / 'open-items.md').write_text(
            f'# Open items\n\n## Decisions\n\n1. {first}\n2. Brief 300.\n3. Merge #12.\n4. Later.\n',
            encoding='utf-8')

    def saved(self):
        return json.loads((STATE / 'open-items-last.json').read_text(encoding='utf-8'))

    def test_the_line_is_not_a_full_section(self):
        self.assertFalse(hook.has_open_items(ONE))
        self.assertIsNotNone(hook.one_line(ONE))
        self.assertIsNone(hook.one_line(ONE + '\n\nMore prose after it.'))
        self.assertIsNotNone(hook.one_line(ONE + '\n\nReply: **next**'))
        self.assertIsNotNone(hook.one_line('- **Open items:** 0 decisions, 1 approval waiting \u2014 next: none\n'))

    def test_first_reply_of_a_sitting_needs_the_full_section(self):
        result = self.decide(ONE)
        self.assertIn('the full section is due (the first reply of a sitting)', result['short'])
        self.assertTrue(result['reason'].startswith(hook.REASON))

    def test_the_line_passes_after_a_full_section_in_the_same_sitting(self):
        self.items('R46 rating.')
        self.assertIsNone(self.decide(floor_reply(10)))
        self.assertEqual(self.saved()['state']['items'], ['R46 rating.', 'Brief 300.', 'Merge #12.'])
        self.assertIsNone(self.decide(ONE, now=NOW + 60))
        self.assertIsNone(self.decide(floor_reply(10), now=NOW + 120))  # a full section always passes
        self.assertEqual(self.decide('Done.', now=NOW + 180)['reason'], hook.LINE_REASON)
        self.assertEqual(self.decide(ONE.split('\nFull list')[0], now=NOW + 240)['reason'], hook.LINE_LINK_REASON)

    def test_a_gap_of_30_minutes_starts_a_sitting(self):
        self.assertIsNone(self.decide(floor_reply(10)))
        self.assertIsNone(self.decide(ONE, now=NOW + 29 * 60))
        result = self.decide(ONE, now=NOW + 29 * 60 + hook.SITTING_GAP)
        self.assertIn('first reply of a sitting', result['short'])

    def test_the_gap_is_measured_to_the_operator_message(self):
        # The operator wrote 2 minutes after the reply; the turn then ran 40 minutes.
        self.assertIsNone(self.decide(floor_reply(10)))
        path = transcript(TEN + [prompt('next', stamp=iso(NOW + 120))])
        (STATE / 'open-items-last.json').write_text(json.dumps(dict(self.saved(), path=path)), encoding='utf-8')
        self.assertIsNone(self.decide(ONE, now=NOW + 40 * 60, path=path))

    def test_an_away_or_back_command_starts_a_sitting(self):
        self.assertIsNone(self.decide(floor_reply(10)))
        (STATE / 'presence-override').write_text(json.dumps(
            {'mode': 'back', 'until': None, 'set_at': NOW + 30}), encoding='utf-8')
        self.assertIn('first reply of a sitting', self.decide(ONE, now=NOW + 60)['short'])

    def test_a_changed_first_item_needs_the_full_section(self):
        self.items('R46 rating.')
        self.assertIsNone(self.decide(floor_reply(10)))
        self.items('**R46 rating.**')  # markup alone is no change
        self.assertIsNone(self.decide(ONE, now=NOW + 60))
        self.items('Brief 301.')
        self.assertIn('the first three items changed', self.decide(ONE, now=NOW + 120)['short'])

    def test_another_transcript_is_another_sitting(self):
        self.assertIsNone(self.decide(floor_reply(10)))
        self.assertIn('first reply of a sitting', self.decide(ONE, path=transcript(TEN + [OPERATOR]))['short'])

    def test_a_reply_written_again_after_a_block_is_saved(self):
        path = transcript(TEN + [prompt('go', uuid='u-9')])
        self.assertIsNotNone(self.decide('Done.', path=path))  # blocked; the lookup is saved for u-9
        self.assertIsNone(hook.decide({'stop_hook_active': True, 'last_assistant_message': floor_reply(10),
                                       'transcript_path': path}, now=NOW + 30))
        self.assertIsNone(self.decide(ONE, now=NOW + 60, path=path))

    def test_a_one_line_bounce_at_a_sittings_start_keeps_the_full_section_due(self):
        path = transcript(TEN + [prompt('go', uuid='u-9')])
        self.assertIsNone(self.decide(floor_reply(10), path=path))
        later = NOW + hook.SITTING_GAP + 60  # a new sitting
        self.assertIn('first reply of a sitting', self.decide(ONE, now=later, path=path)['short'])
        # Written again with only the one line: never checked twice, and the sitting stays due.
        self.assertIsNone(hook.decide({'stop_hook_active': True, 'last_assistant_message': ONE,
                                       'transcript_path': path}, now=later + 30))
        self.assertTrue(self.saved()['sitting_due'])
        self.assertIn('first reply of a sitting', self.decide(ONE, now=later + 60, path=path)['short'])
        self.assertIsNone(self.decide(floor_reply(10), now=later + 90, path=path))
        self.assertFalse(self.saved()['sitting_due'])
        self.assertIsNone(self.decide(ONE, now=later + 120, path=path))


class InputArraysTest(unittest.TestCase):
    """The running work from the Stop input's background_tasks and session_crons, the transcript
    as the fallback (https://code.claude.com/docs/en/hooks#stop-input)."""

    def tearDown(self):
        clear_state('usage.json', 'independent-work.md')

    @staticmethod
    def agents(n, kind='rl-agent-prep'):
        return [{'id': f'a{k}', 'type': 'subagent', 'status': 'running', 'description': f'Build {k}',
                 'agent_type': kind} for k in range(n)]

    def test_substantive_agents_from_the_input(self):
        tasks = self.agents(2) + [
            {'id': 's1', 'type': 'subagent', 'status': 'running', 'description': 'Scan', 'agent_type': 'rl-agent-scanner'},
            {'id': 'w1', 'type': 'subagent', 'status': 'running', 'description': 'Watch CI', 'agent_type': 'x'},
            {'id': 'd1', 'type': 'subagent', 'status': 'completed', 'description': 'Done', 'agent_type': 'rl-agent-prep'},
            {'id': 'b1', 'type': 'shell', 'status': 'running', 'description': 'sleep', 'command': 'sleep 9'}]
        data = {'background_tasks': tasks}
        self.assertEqual(hook.input_agents(data), {'a0', 'a1'})
        self.assertEqual(hook.input_agents(data, every=True), {'a0', 'a1', 's1', 'w1'})
        self.assertIsNone(hook.input_agents({}))

    def test_the_floor_reads_the_input_over_the_transcript(self):
        save_usage()
        lines = [launch(a) for a in FLOOR_AGENTS[:11]] + [OPERATOR]
        data = {'last_assistant_message': floor_reply(2), 'transcript_path': transcript(lines),
                'background_tasks': self.agents(2), 'session_crons': []}
        self.assertIn('running 2', decide(data, now=NOW)['short'])
        data.update(background_tasks=self.agents(11), transcript_path=transcript(WAKE + [OPERATOR]),
                    last_assistant_message=floor_reply(11))
        self.assertIsNone(decide(data, now=NOW))

    def test_the_count_line_is_checked_against_the_input(self):
        data = {'last_assistant_message': floor_reply(10), 'transcript_path': transcript(TEN + [OPERATOR]),
                'background_tasks': self.agents(4), 'session_crons': []}
        self.assertIn('the session shows 4 running', decide(data)['short'])

    def resume(self, tasks, crons, lines=None):
        save_usage(five=15.0, seven=52.0)  # the pace holds; the deadline is 18:47:30 New York
        return decide({'last_assistant_message': floor_reply(0), 'transcript_path': transcript(lines or [OPERATOR]),
                       'background_tasks': tasks, 'session_crons': crons}, now=NOW)

    def test_wake_sources_from_the_input(self):
        self.assertIn(RESUME, self.resume([], [], WAKE + [OPERATOR])['reason'])  # the input wins
        shell = [{'id': 'b1', 'type': 'shell', 'status': 'running', 'description': 'wait'}]
        self.assertIsNone(self.resume(shell, []))
        one_shot = [{'id': 'c1', 'schedule': '47 18 28 12 *', 'recurring': False, 'prompt': 'Pace check'}]
        self.assertIsNone(self.resume([], one_shot))
        late = [{'id': 'c2', 'schedule': '50 19 28 12 *', 'recurring': False, 'prompt': 'Pace check'}]
        self.assertIn('Wake: nothing wakes the session by 2026-12-28 18:47', self.resume([], late)['short'])
        overdue = [{'id': 'c3', 'schedule': '0 18 28 12 *', 'recurring': False, 'prompt': 'Pace check'}]
        self.assertIsNone(self.resume([], overdue))  # due already: it fires as the turn ends
        recurring = [{'id': 'c4', 'schedule': '*/10 * * * *', 'recurring': True, 'prompt': 'tick'}]
        self.assertIsNone(self.resume([], recurring))
        self.assertIsNone(self.resume([], [{'id': 'c5', 'schedule': 'not a cron', 'recurring': False}]))

    def test_without_the_arrays_the_transcript_is_read(self):
        save_usage(five=15.0, seven=52.0)
        data = {'last_assistant_message': floor_reply(0), 'transcript_path': transcript(WAKE + [OPERATOR])}
        self.assertIsNone(decide(data, now=NOW))
        self.assertIsNone(hook.input_wake({'background_tasks': []}, NOW))

    def test_unrecognized_types_fall_back_to_the_transcript(self):
        # The documented values are not yet confirmed from a real input: a list naming no agent
        # type, or an empty list while the transcript shows agents, gives the transcript's count.
        path = transcript([launch(a) for a in FLOOR_AGENTS[:3]] + [OPERATOR])
        for tasks in ([{'id': 'x1', 'type': 'task', 'status': 'running', 'agent_type': 'rl-agent-prep'}], []):
            self.assertIsNone(hook.input_agents({'background_tasks': tasks}))
            self.assertEqual(len(hook.agents_now({'background_tasks': tasks}, path)), 3, tasks)
        for kind in ('subagent', 'agent', 'local_agent'):
            tasks = [{'id': 'k1', 'type': kind, 'status': 'running', 'agent_type': 'rl-agent-prep', 'description': 'Build'}]
            self.assertEqual(hook.agents_now({'background_tasks': tasks}, path), {'k1'}, kind)
        # Only finished agents listed: the type is recognized, so the input's empty count stands.
        done = [{'id': 'k2', 'type': 'subagent', 'status': 'completed', 'agent_type': 'rl-agent-prep'}]
        self.assertEqual(hook.agents_now({'background_tasks': done}, path), set())
        # An empty list with no agent in the transcript: 0 either way.
        self.assertEqual(hook.agents_now({'background_tasks': []}, transcript([OPERATOR])), set())

    def test_agent_types_are_the_status_lines(self):
        # One list for both: the status line's agent count and the hook's.
        self.assertIs(hook.AGENT_TYPES, hook.usage.AGENT_TASK_TYPES)
        self.assertIn('local_agent', hook.AGENT_TYPES)

    def test_wake_adds_the_transcript_agents_when_the_list_names_none(self):
        path = transcript([launch(FLOOR_AGENTS[0]), OPERATOR])
        running, _ = hook.input_wake({'background_tasks': [], 'session_crons': []}, NOW, path)
        self.assertEqual(running, {FLOOR_AGENTS[0]})
        tasks = [{'id': 'k1', 'type': 'subagent', 'status': 'completed'}]
        running, _ = hook.input_wake({'background_tasks': tasks, 'session_crons': []}, NOW, path)
        self.assertEqual(running, set())

    def test_a_one_shot_without_a_day_or_month_never_fires_in_the_past(self):
        # NOW is 2026-12-28 18:20 New York. A daily schedule read from 7 days back would always
        # find a match already due; with no creation time its next match after now is taken.
        daily = {'id': 'c6', 'schedule': '30 9 * * *', 'recurring': False}
        self.assertEqual(hook.cron_fire(daily, NOW), NOW + 15 * 3600 + 10 * 60)  # 09:30 tomorrow
        self.assertEqual(hook.cron_fire(dict(daily, schedule='40 18 * * *'), NOW), NOW + 20 * 60)
        self.assertEqual(hook.cron_fire(dict(daily, schedule='30 9 * 12 *'), NOW), NOW + 15 * 3600 + 10 * 60)
        # A pinned day and month still reads its single fire time from the past: due, so now.
        self.assertEqual(hook.cron_fire(dict(daily, schedule='0 18 28 12 *'), NOW), NOW)
        # A creation time wins: the first match after it, or now once that has passed.
        self.assertEqual(hook.cron_fire(daily, NOW, created=NOW - 86400), NOW)  # 09:30 today, due
        self.assertEqual(hook.cron_fire(dict(daily, schedule='50 19 * * *'), NOW, created=NOW - 86400),
                         NOW)  # 19:50 yesterday, so now
        self.assertEqual(hook.cron_fire(dict(daily, schedule='50 19 * * *'), NOW, created=NOW - 3600),
                         NOW + 90 * 60)  # 19:50 today
        self.assertIsNone(hook.cron_fire(dict(daily, schedule='not a cron'), NOW))
        self.assertIn('Wake: nothing wakes the session by 2026-12-28 18:47', self.resume([], [daily])['short'])

    def test_a_one_shot_reads_its_creation_time_from_the_transcript(self):
        late = [{'id': 'j7', 'schedule': '50 19 * * *', 'recurring': False, 'prompt': 'Pace check: resume'}]
        self.assertIn('Wake: nothing wakes', self.resume([], late)['short'])  # 19:50 today
        made = cron_create('50 19 * * *', job='j7', when=NOW - 86400 + 3600)  # 19:20 yesterday
        self.assertIsNone(self.resume([], late, made + [OPERATOR]))  # 19:50 yesterday: due, fires now

    def test_schedule_wakeup_counts_on_the_input_path(self):
        # A ScheduleWakeup is no session cron: the transcript's pending one is a wake source.
        self.assertIsNone(self.resume([], [], wakeup(1200, NOW - 60) + [OPERATOR]))
        self.assertIn(RESUME, self.resume([], [], wakeup(1200, NOW - 60, stop=True) + [OPERATOR])['reason'])
        self.assertIn(RESUME, self.resume([], [], wakeup(3600, NOW - 60) + [OPERATOR])['reason'])  # 19:19, too late

    def test_each_stop_writes_a_sample_without_prompts_or_commands(self):
        sample = STATE / 'stop-input-sample.json'
        sample.unlink(missing_ok=True)
        tasks = self.agents(1) + [{'id': 'b1', 'type': 'shell', 'status': 'running', 'description': 'secret words',
                                   'command': 'cat secret'}]
        crons = [{'id': 'c1', 'schedule': '47 18 28 12 *', 'recurring': False, 'prompt': 'Pace check: x'}]
        hook.decide({'stop_hook_active': True, 'background_tasks': tasks, 'session_crons': crons}, now=NOW)
        saved = json.loads(sample.read_text(encoding='utf-8'))
        self.assertEqual(saved['background_tasks'], [
            {'id': 'a0', 'type': 'subagent', 'status': 'running', 'agent_type': 'rl-agent-prep'},
            {'id': 'b1', 'type': 'shell', 'status': 'running'}])
        self.assertEqual(saved['session_crons'], [{'id': 'c1', 'schedule': '47 18 28 12 *', 'recurring': False}])
        self.assertEqual((saved['saved_at'], saved['agent_count_from']), (NOW, 'background_tasks'))
        self.assertNotIn('secret', sample.read_text(encoding='utf-8'))
        self.assertNotIn('Pace check', sample.read_text(encoding='utf-8'))
        hook.decide({'stop_hook_active': True}, now=NOW)
        saved = json.loads(sample.read_text(encoding='utf-8'))
        self.assertEqual((saved['background_tasks'], saved['session_crons'], saved['agent_count_from']),
                         (None, None, 'transcript'))
        sample.unlink()


class StaleRunTest(unittest.TestCase):
    """A run named as waiting that no longer waits is refused (2026-12-31: an approved apply run
    was listed for about 40 minutes)."""

    setUp = WaitingApprovalsTest.setUp
    tearDown = WaitingApprovalsTest.tearDown
    fake = WaitingApprovalsTest.fake
    reply = WaitingApprovalsTest.reply
    decide = WaitingApprovalsTest.decide

    def test_a_run_no_longer_waiting_is_refused(self):
        self.fake(infra='[]')
        result = self.decide(self.reply(f'- Waiting approvals: russetleaf-infra apply run {INFRA_URL} (waiting 1 h)\n'))
        self.assertTrue(result['short'].startswith(f'Run {INFRA_RUN} is not in the waiting list at 18:20: remove '
                                                   'it from the reply and from open-items.md.'), result['short'])
        self.assertIn('not in the waiting list the hook\'s lookup of russetleaf-infra gave at 18:20 New York',
                      result['reason'])
        self.assertIn('approved, rejected or finished before then, or never waited', result['reason'])

    def test_as_an_action_item_too_and_after_the_one_line(self):
        self.fake(infra='[]')
        reply = self.reply().replace('1. None', f'1. Approve russetleaf-infra apply run {INFRA_URL}.')
        self.assertIn(f'Run {INFRA_RUN} is not in the waiting list', self.decide(reply)['short'])
        self.assertEqual(hook.listed_runs(ONE + f'\nWaiting approvals: {INFRA_URL}'),
                         [('russetleaf-infra', str(INFRA_RUN))])

    def test_a_run_in_a_repo_without_a_clone_is_not_refused(self):
        # Clones of russetleaf-docs and russetleaf-infra only: a gitops run cannot be checked.
        self.fake(infra='[]')
        gitops = 'https://github.com/russetleaf/russetleaf-gitops/actions/runs/777'
        result = self.decide(self.reply(f'- Waiting approvals: {gitops}\n- Waiting approvals: {INFRA_URL}\n'))
        self.assertIn(f'Run {INFRA_RUN} is not in the waiting list', result['short'])
        self.assertNotIn('Run 777', result['short'])
        self.assertIsNone(self.decide(self.reply(f'- Waiting approvals: {gitops}\n')))

    def test_a_repo_whose_lookup_failed_is_not_checked(self):
        # The infra lookup fails; the docs lookup answers: an infra run is not refused.
        self.fake(infra='not json')
        result = self.decide(self.reply(f'- Waiting approvals: {INFRA_URL}\n'))
        self.assertNotIn('decision', result)
        self.assertIn('russetleaf-infra: rl-agent-gh gave no JSON list', result['systemMessage'])
        docs = 'https://github.com/russetleaf/russetleaf-docs/actions/runs/555'
        result = self.decide(self.reply(f'- Waiting approvals: {docs}\n'))
        self.assertIn('Run 555 is not in the waiting list', result['short'])

    def test_a_reused_lookup_refuses_only_runs_known_before_it(self):
        # The lookup ran at the operator's prompt (NOW); a tick an hour later reuses it. A run
        # first named in the transcript after the lookup may have started waiting since: no
        # refusal. One named before it is refused.
        self.fake(infra='[]')
        other = 'https://github.com/russetleaf/russetleaf-infra/actions/runs/888'
        first = [prompt('go', uuid='u-1'), stamped('assistant', [{'type': 'text', 'text': f'Seen {INFRA_URL}'}],
                                                    when=NOW - 600)]
        path = transcript(first)
        self.assertIsNotNone(decide({'last_assistant_message': 'Done.', 'transcript_path': path}, now=NOW))
        later = first + [reply_entry('Done.'), TICK,
                         stamped('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': other}],
                                 when=NOW + 3000)]
        Path(path).write_text('\n'.join(later) + '\n', encoding='utf-8')
        self.assertIsNone(decide({'last_assistant_message': self.reply(f'- Waiting approvals: {other}\n'),
                                  'transcript_path': path}, now=NOW + 3600))
        result = decide({'last_assistant_message': self.reply(f'- Waiting approvals: {INFRA_URL}\n'),
                         'transcript_path': path}, now=NOW + 3600)
        self.assertIn(f'Run {INFRA_RUN} is not in the waiting list at 18:20', result['short'])
        Path(hook.state_path(hook.WAITING_CACHE)).unlink(missing_ok=True)

    def test_a_run_link_elsewhere_passes(self):
        self.fake(infra='[]')
        self.assertIsNone(self.decide(f'Apply run {INFRA_URL} finished.\n\n' + self.reply()))

    def test_a_run_still_waiting_passes(self):
        self.fake()
        self.assertIsNone(self.decide(self.reply(f'- Waiting approvals: {INFRA_URL} (waiting 19 h)\n')))

    def test_fails_open_when_the_lookup_cannot_run(self):
        self.fake(infra='[]', extra='exit 1\n')
        result = self.decide(self.reply(f'- Waiting approvals: {INFRA_URL}\n'))
        self.assertNotIn('decision', result)
        self.assertIn('rl-agent-gh exited 1', result['systemMessage'])

    def test_the_one_line_count_below_the_runs_is_refused(self):
        self.fake()
        (self.state / 'open-items.md').write_text(f'# Open items\n\n## Decisions\n\n1. Approve {INFRA_URL}\n',
                                                  encoding='utf-8')
        line = ONE  # "0 approvals waiting" while one run waits
        with mock.patch.object(hook, 'full_due', return_value=''):
            result = self.decide(line)
            self.assertIn('Open items: 0 approvals waiting written, 1 runs wait - write 1.', result['short'])
            self.assertIsNone(self.decide(line.replace('0 approvals waiting', '1 approval waiting')))


class ConsoleTestSessionTest(unittest.TestCase):
    """RL_CONSOLE_TEST=1: the console's test session gets the safety checks only (first run of the
    console, 2026-12-31)."""

    def setUp(self):
        self.dir = Path(STATE_HOME) / 'russetleaf'
        self.dir.mkdir(parents=True, exist_ok=True)
        # A window over its stop: the coordinator would be sent the usage stop on any reply.
        (self.dir / 'usage.json').write_text(json.dumps({
            'five_hour_used_percentage': 95.0, 'five_hour_resets_at': RESET,
            'seven_day_used_percentage': 40.0, 'seven_day_resets_at': RESET + 86400,
            'saved_at': NOW - 60}), encoding='utf-8')
        for name in ('open-items-last.json', 'stop-input-sample.json'):
            (self.dir / name).unlink(missing_ok=True)
        # All three conditions of decision 6, B: the variable, the ID and test=1.
        self.console_file(f'{CONSOLE_ID}\ntest=1\n')
        patcher = mock.patch.dict(os.environ, {hook.CONSOLE_TEST_ENV: '1'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        (self.dir / 'usage.json').unlink(missing_ok=True)
        (self.dir / 'console-session').unlink(missing_ok=True)

    def console_file(self, text):
        (self.dir / 'console-session').write_text(text, encoding='utf-8')

    def decide(self, reply, lines=(), session=CONSOLE_ID):
        """hook.decide() in the test session, which writes no hook-reason.md: the reason is the
        full text, given as 'short' too; a normal session goes through the module's decide()."""
        path = transcript([entry('user', 'how do I copy out of tmux?')] + list(lines))
        data = {'transcript_path': path, 'last_assistant_message': reply,
                'background_tasks': [], 'session_crons': [], 'session_id': session}
        if not hook.console_test_session(data):
            return decide(data, now=NOW)
        REASON_PATH.unlink(missing_ok=True)
        result = hook.decide(data, now=NOW)
        self.assertFalse(REASON_PATH.exists(), 'the test session wrote hook-reason.md')
        return dict(result, short=result['reason']) if result else result

    def test_a_block_writes_no_reason_file_and_carries_the_full_text(self):
        result = self.decide(MERGE)
        self.assertEqual(result['decision'], 'block')
        self.assertNotIn(hook.REASON_FILE_TEXT, result['reason'])
        self.assertIn(hook.COPY_REASON, result['reason'])

    def test_the_name_is_fixed_for_the_launcher(self):
        self.assertEqual(hook.CONSOLE_TEST_ENV, 'RL_CONSOLE_TEST')

    def test_a_plain_reply_passes_without_open_items_pace_or_usage_stop(self):
        self.assertIsNone(self.decide('Select with the mouse while holding Shift.'))
        self.assertFalse((self.dir / 'open-items-last.json').exists())
        self.assertFalse((self.dir / 'stop-input-sample.json').exists())

    def test_an_empty_reply_and_a_bounce_pass(self):
        self.assertIsNone(self.decide(''))
        self.assertIsNone(decide({'stop_hook_active': True, 'last_assistant_message': 'x'}, now=NOW))

    def test_the_same_reply_is_sent_back_in_a_normal_session(self):
        with mock.patch.dict(os.environ, {hook.CONSOLE_TEST_ENV: ''}):
            result = self.decide('Select with the mouse while holding Shift.')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Usage stop', result['short'])

    def test_only_the_value_1_marks_the_test_session(self):
        data = {'session_id': CONSOLE_ID}
        for value in ('0', 'true', 'yes', ' 1'):
            with mock.patch.dict(os.environ, {hook.CONSOLE_TEST_ENV: value}):
                self.assertFalse(hook.console_test_session(data), value)
                self.assertIsNone(hook.console_test_state(data), value)
        self.assertTrue(hook.console_test_session(data))

    # Quiet-interface decision 6, B (2027-01-02): the exemption is tied to the launcher.
    def assert_ignored(self):
        result = self.decide('Select with the mouse while holding Shift.')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Usage stop', result['short'])
        self.assertEqual(result['systemMessage'].split('\n')[0], hook.CONSOLE_TEST_IGNORED)

    def test_all_three_holding_gives_the_exemption(self):
        self.assertEqual(hook.console_test_state({'session_id': CONSOLE_ID}), 'exempt')
        self.assertIsNone(self.decide('Select with the mouse while holding Shift.'))

    def test_the_variable_alone_is_ignored(self):
        (self.dir / 'console-session').unlink()
        self.assertEqual(hook.console_test_state({'session_id': CONSOLE_ID}), 'ignored')
        self.assert_ignored()

    def test_an_id_mismatch_is_ignored(self):
        self.console_file('99999999-2222-3333-4444-555555555555\ntest=1\n')
        self.assert_ignored()

    def test_test_0_is_ignored(self):
        self.console_file(f'{CONSOLE_ID}\ntest=0\n')
        self.assert_ignored()
        self.console_file(f'{CONSOLE_ID}\n')
        self.assert_ignored()

    def test_no_session_id_is_ignored(self):
        self.assertEqual(hook.console_test_state({}), 'ignored')

    def test_an_unreadable_file_is_ignored(self):
        """A console-session file that exists but cannot be read fails closed: every check
        applies, as when the file is missing."""
        path = self.dir / 'console-session'
        path.write_bytes(CONSOLE_ID.encode() + b'\ntest=1\n\xff\xfe')
        self.assertEqual(hook.console_test_state({'session_id': CONSOLE_ID}), 'ignored')
        self.assert_ignored()
        if os.geteuid() == 0:
            return  # root reads a file of mode 000, so the permission case cannot be tested
        self.console_file(f'{CONSOLE_ID}\ntest=1\n')
        path.chmod(0)  # tearDown removes it; unlinking needs only the folder's permissions
        self.assertEqual(hook.console_test_state({'session_id': CONSOLE_ID}), 'ignored')
        self.assert_ignored()

    def test_without_the_usage_module_the_variable_is_ignored(self):
        with mock.patch.object(hook, 'usage', None):
            self.assertEqual(hook.console_test_state({'session_id': CONSOLE_ID}), 'ignored')

    def test_no_variable_adds_no_line(self):
        with mock.patch.dict(os.environ, {hook.CONSOLE_TEST_ENV: ''}):
            result = self.decide('Select with the mouse while holding Shift.')
        self.assertNotIn('systemMessage', result)

    def test_an_uncopied_block_is_still_sent_back(self):
        result = self.decide(MERGE)
        self.assertEqual(result['decision'], 'block')
        self.assertIn(hook.COPY_REASON, result['reason'])
        self.assertNotIn('Usage stop', result['short'])
        self.assertNotIn('Open items', result['short'])

    def test_a_decision_brief_out_of_form_is_still_sent_back(self):
        result = self.decide('**Decision 1 of 2: the terminal**\n\nPick one.')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('Decision brief', result['short'])

    def test_a_reply_line_answering_a_decision_is_still_checked(self):
        result = self.decide('Done.\n\nReply: 4.7: C')
        self.assertEqual(result['decision'], 'block')
        self.assertIn('answers decision 4.7', result['reason'])

    def test_no_waiting_runs_lookup(self):
        with mock.patch.object(hook, 'start_lookup', side_effect=AssertionError('lookup started')):
            self.assertIsNone(self.decide('Plain answer.'))
