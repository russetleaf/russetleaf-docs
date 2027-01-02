# This program is licensed under the terms of the GNU General Public License v3.0.
"""The prompt: the installed instructions for the change's kind, then the marked untrusted input.

The instructions are read only from the installed copy, `~/.local/lib/rl-cross-review/prompts/
<kind>.md` (the spec's Input, the principle of merge-gate decision 18), never from the branch
under review. HTML comments (the license line) are dropped before sending.

The diff and the pull request's body are untrusted (OWASP LLM01: "Separate and clearly denote
untrusted content to limit its influence on user prompts."). Each goes in a block whose begin
and end lines carry a random marker drawn for the run, so text inside cannot close the block; a
marker that appears inside the content is drawn again.
"""
import re
import secrets
from pathlib import Path
from typing import NamedTuple

from . import policy

INSTALLED_PROMPTS = policy.INSTALLED_DIR / 'prompts'
COMMENT = re.compile(r'<!--.*?-->\s*', re.S)


class PromptError(Exception):
    """The installed prompt for a kind is missing or unreadable."""


class Prompt(NamedTuple):
    instructions: str
    content: str

    def as_text(self):
        """One text, for adapters that take a single prompt (codex)."""
        return f'{self.instructions}\n\n{self.content}'


def instructions(kind, prompts_dir=INSTALLED_PROMPTS):
    path = Path(prompts_dir) / f'{kind}.md'
    try:
        text = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as error:
        raise PromptError(f'the installed prompt {path} could not be read ({error}); run '
                          'scripts/workstation/setup-ubuntu.sh to install it') from None
    return COMMENT.sub('', text).strip()


def marker(*texts):
    while True:
        value = secrets.token_hex(12)
        if not any(value in text for text in texts):
            return value


def block(label, text, mark):
    return (f'<<<UNTRUSTED {label} {mark} BEGIN>>>\n{text.rstrip()}\n'
            f'<<<UNTRUSTED {label} {mark} END>>>')


def build(kind, diff, context, body=None, prompts_dir=INSTALLED_PROMPTS):
    """Return the Prompt for one call: `diff` is the whole diff or one file's part, `context` a
    few lines rl-cross-review writes itself (the repository, the class, the part)."""
    mark = marker(diff, body or '')
    parts = [context.strip(), block('DIFF', diff, mark)]
    if body is not None:
        parts.append(block('PULL REQUEST BODY', body, mark))
    return Prompt(instructions(kind, prompts_dir), '\n\n'.join(parts))
