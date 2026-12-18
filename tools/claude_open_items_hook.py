#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Claude Code Stop hook: send a reply back if it does not end with its open items.

AGENTS.md (hand-offs): a coding agent ends every reply with an **Open items** list of the
things it has said it is going to do and has not finished, or "None", so the operator
never has to remember the agent's work for it (decision log, 2026-12-18).

Reads the hook's JSON from stdin. The reply is `last_assistant_message` when Claude Code
gives it, otherwise the text Claude wrote after the operator's last prompt, read from the
session's transcript. When the reply's last part has no "Open items" heading, the hook
blocks the stop with the reason, which Claude Code passes back to Claude to finish the
reply. It never blocks twice in a row (`stop_hook_active`), so it cannot loop, and it
lets the stop through when it cannot read the reply.

Configured in .claude/settings.json.
"""
import json
import re
import sys

# The heading may be Markdown (## Open items), bold (**Open items**) or plain, with a colon.
HEADING = re.compile(r'^\s*(#{1,6}\s*)?(\*\*|__)?open items\b', re.IGNORECASE | re.MULTILINE)
# The list must be near the end: within this many characters of the reply's last one.
TAIL = 4000

REASON = (
    'The reply does not end with its open items. AGENTS.md (hand-offs): end every reply '
    'with an "Open items" list of what you have said you are going to do and have not '
    'finished, or "None". Add it now, as the end of the reply, without repeating the rest.'
)


def is_prompt(entry):
    """True for the operator's own prompt; tool results also arrive as user entries."""
    if entry.get('type') != 'user':
        return False
    content = (entry.get('message') or {}).get('content')
    if isinstance(content, str):
        return True
    if isinstance(content, list):
        return any(isinstance(b, dict) and b.get('type') == 'text' for b in content)
    return False


def reply_from_transcript(path):
    """The text Claude wrote after the operator's last prompt, or None."""
    texts = []
    try:
        with open(path, encoding='utf-8') as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if is_prompt(entry):
                    texts = []
                elif entry.get('type') == 'assistant':
                    for block in (entry.get('message') or {}).get('content') or []:
                        if isinstance(block, dict) and block.get('type') == 'text':
                            texts.append(block.get('text') or '')
    except OSError:
        return None
    return '\n'.join(texts) if texts else None


def has_open_items(reply):
    return bool(HEADING.search(reply[-TAIL:]))


def decide(data):
    """The hook's output for its input: None to let the stop through, or a block."""
    if data.get('stop_hook_active'):
        return None
    reply = data.get('last_assistant_message')
    if not isinstance(reply, str) or not reply.strip():
        reply = reply_from_transcript(data.get('transcript_path') or '')
    if not reply or has_open_items(reply):
        return None
    return {'decision': 'block', 'reason': REASON}


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    result = decide(data if isinstance(data, dict) else {})
    if result:
        print(json.dumps(result))
    return 0


if __name__ == '__main__':
    sys.exit(main())
