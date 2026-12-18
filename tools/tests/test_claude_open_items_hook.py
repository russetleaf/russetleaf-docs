# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_open_items_hook.py: which replies it sends back."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_open_items_hook as hook  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / 'claude_open_items_hook.py'


def entry(kind, content):
    return json.dumps({'type': kind, 'message': {'role': kind, 'content': content}})


def transcript(lines):
    f = tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False, encoding='utf-8')
    f.write('\n'.join(lines) + '\n')
    f.close()
    return f.name


class HeadingTest(unittest.TestCase):
    def test_headings_accepted(self):
        for text in ['Done.\n\n## Open items\n\n- push', 'Done.\n\n**Open items:** none',
                     'Done.\n\nOpen items: None', 'x\n### open items\n- a']:
            self.assertTrue(hook.has_open_items(text), text)

    def test_missing_or_early_heading_refused(self):
        self.assertFalse(hook.has_open_items('Done. Reply: next'))
        self.assertFalse(hook.has_open_items('## Open items\n- a\n\n' + 'x' * 5000))
        self.assertFalse(hook.has_open_items('There are no open items mentioned in passing? no'))


class DecideTest(unittest.TestCase):
    def test_last_assistant_message_used(self):
        self.assertEqual(hook.decide({'last_assistant_message': 'Reply: next'})['decision'], 'block')
        self.assertIsNone(hook.decide({'last_assistant_message': 'x\n\n## Open items\n\nNone'}))

    def test_never_blocks_twice(self):
        self.assertIsNone(hook.decide({'stop_hook_active': True, 'last_assistant_message': 'x'}))

    def test_reply_read_from_transcript_after_last_prompt(self):
        path = transcript([
            entry('user', 'first prompt'),
            entry('assistant', [{'type': 'text', 'text': 'old\n\n## Open items\n\nNone'}]),
            entry('user', [{'type': 'text', 'text': 'second prompt'}]),
            entry('assistant', [{'type': 'text', 'text': 'Working on it.'}]),
            entry('assistant', [{'type': 'tool_use', 'id': 't', 'name': 'Bash', 'input': {}}]),
            entry('user', [{'type': 'tool_result', 'tool_use_id': 't', 'content': 'ok'}]),
            entry('assistant', [{'type': 'text', 'text': 'Done. Reply: next'}]),
        ])
        self.assertEqual(hook.decide({'transcript_path': path})['decision'], 'block')
        path = transcript([
            entry('user', 'prompt'),
            entry('assistant', [{'type': 'text', 'text': 'Done.\n\n## Open items\n\n- push'}]),
        ])
        self.assertIsNone(hook.decide({'transcript_path': path}))

    def test_unreadable_reply_lets_stop_through(self):
        self.assertIsNone(hook.decide({'transcript_path': '/nonexistent/t.jsonl'}))
        self.assertIsNone(hook.decide({}))


class ScriptTest(unittest.TestCase):
    def run_hook(self, stdin):
        return subprocess.run([sys.executable, str(HOOK)], input=stdin, capture_output=True,
                              text=True, check=False)

    def test_blocks_with_json(self):
        result = self.run_hook(json.dumps({'last_assistant_message': 'Reply: next'}))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['decision'], 'block')

    def test_silent_when_listed_or_bad_input(self):
        for stdin in [json.dumps({'last_assistant_message': 'a\n\n**Open items:** none'}), 'not json']:
            result = self.run_hook(stdin)
            self.assertEqual((result.returncode, result.stdout), (0, ''))


if __name__ == '__main__':
    unittest.main()
