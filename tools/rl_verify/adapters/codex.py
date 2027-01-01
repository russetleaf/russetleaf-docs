# This program is licensed under the terms of the GNU General Public License v3.0.
"""The `codex` adapter: `codex exec --json`, its JSON Lines events read into a Result.

Decision 5, answered C: Codex on a ChatGPT Plus account used only by `rl-verify`. The command:

  codex exec --json --output-schema <answer-v1.json> --ephemeral --sandbox read-only
             -m <model> -C <clone> -c cli_auth_credentials_store="keyring" -

  - `--output-schema`: "request a final response that conforms to a JSON Schema."; the answer is
    validated again by `rl-verify` (schema.py);
  - `--ephemeral`: "Use `--ephemeral` when you don't want to persist session rollout files to
    disk.";
  - `--sandbox read-only`: the default ("By default, `codex exec` runs in a read-only
    sandbox."), named so a configuration file cannot widen it;
  - `cli_auth_credentials_store="keyring"`: "`keyring` stores credentials in your operating
    system credential store and fails if it is unavailable." (learn.chatgpt.com/docs/auth), so
    the run fails rather than fall back to a plaintext `auth.json`;
  - `-`: the prompt is read from standard input, never put on the command line.
  (learn.chatgpt.com/docs/non-interactive-mode, read 2027-01-01; the test run of the spec's
  Tasks confirms the flags, the stdin prompt and the events on the real account.)

The child's environment is ENV_KEEP and CODEX_HOME only: the provider's `codex_home`, a folder
used by nothing else, so this sign-in is kept apart from any other Codex sign-in on the
workstation. A `codex_home` holding `auth.json` (a plaintext sign-in) refuses the run. Under
decision 5's option A, a key named by `key_attributes` is read from the keyring and set as
CODEX_API_KEY in the child's environment alone ("set `CODEX_API_KEY` only for the Codex
invocation that needs it").

The events (the same page): `thread.started`, `turn.started`, `turn.completed` with `usage`
(`input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_output_tokens`),
`turn.failed`, `item.*` and `error`. The answer is the text of the last `item.completed` whose
item is an `agent_message` (the page does not say how to find the final message; this is the
reading the test run confirms). No event is documented as naming the model, so
`model_answered` is read only from a `model` field if an event carries one, and is otherwise
None, which makes the run `unconfirmed-model` (the spec's rule). A failure whose message speaks
of a usage limit is a refusal for the budget (`skipped-by-budget`), not a failure; its wording
is not documented, so USAGE_LIMIT is checked against the test run's record.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from . import AdapterError, Result, child_env, computed_cost, read_key

USAGE_LIMIT = re.compile(r'usage limit|hit your limit|quota|limit.{0,40}reset', re.I)
DEFAULT_TIMEOUT_SECONDS = 900


def codex_home(settings):
    value = settings.get('codex_home')
    if not isinstance(value, str) or not value:
        raise AdapterError('the codex provider needs codex_home, a folder used only by '
                           'rl-verify')
    return Path(os.path.expanduser(value))


def preflight(home):
    """Refuse a Codex home that is missing or holds a plaintext sign-in."""
    if not home.is_dir():
        raise AdapterError(f'the Codex home {home} does not exist; sign in from the setup guide')
    if (home / 'auth.json').exists():
        raise AdapterError(f'{home}/auth.json exists: the sign-in is stored in plaintext, not '
                           'the OS keyring; the run is refused (decision 5, C)')


def command(request, home):
    provider = request.provider
    return [provider.settings.get('codex_bin', 'codex'), 'exec', '--json',
            '--output-schema', str(request.answer_schema), '--ephemeral',
            '--sandbox', 'read-only', '-m', provider.model, '-C', str(request.clone),
            '-c', 'cli_auth_credentials_store="keyring"', '-']


def usage_tokens(usage):
    def count(name):
        value = usage.get(name)
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    return {'input': count('input_tokens'), 'cached_input': count('cached_input_tokens'),
            'output': count('output_tokens'), 'reasoning': count('reasoning_output_tokens')}


def parse_events(text):
    """Return (final text, tokens, model named, failure messages) from JSON Lines output."""
    final, tokens, model, failures, events = None, None, None, [], 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        events += 1
        kind = event.get('type')
        if isinstance(event.get('model'), str) and event['model']:
            model = event['model']
        if kind == 'item.completed':
            item = event.get('item')
            if isinstance(item, dict) and item.get('type') == 'agent_message':
                if isinstance(item.get('text'), str):
                    final = item['text']
        elif kind == 'turn.completed' and isinstance(event.get('usage'), dict):
            tokens = usage_tokens(event['usage'])
        elif kind in ('turn.failed', 'error'):
            error = event.get('error') if kind == 'turn.failed' else event
            message = error.get('message') if isinstance(error, dict) else None
            failures.append(message if isinstance(message, str) else kind)
    if events == 0:
        failures.append('codex printed no JSON events')
    return final, tokens, model, failures


def call(request):
    provider = request.provider
    environ = os.environ if request.environ is None else request.environ
    home = codex_home(provider.settings)
    preflight(home)
    extra = {'CODEX_HOME': str(home)}
    key = read_key(provider.settings, request.run)
    if key is not None:
        extra['CODEX_API_KEY'] = key
    timeout = provider.settings.get('timeout_seconds', DEFAULT_TIMEOUT_SECONDS)
    try:
        completed = request.run(command(request, home), input=request.prompt.as_text(),
                                capture_output=True, text=True, env=child_env(environ, extra),
                                cwd=str(request.clone), timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return Result(error=f'codex did not finish in {timeout} seconds')
    except OSError as error:
        return Result(error=f'codex could not run ({error.strerror or error})')
    final, tokens, model, failures = parse_events(completed.stdout)
    cost, source = computed_cost(tokens, provider.settings.get('prices'))
    result = Result(model_answered=model, tokens=tokens, cost_usd=cost, cost_source=source)
    messages = failures + ([completed.stderr.strip()[-300:]] if completed.returncode else [])
    limit = next((message for message in messages if message and USAGE_LIMIT.search(message)),
                 None)
    if limit:
        result.budget_refusal = f'codex refused the run for a usage limit: {limit[:300]}'
        return result
    if completed.returncode != 0 or final is None:
        detail = '; '.join(message for message in messages if message)[:300] or 'no answer'
        result.error = f'codex exited {completed.returncode}: {detail}'
        return result
    try:
        result.answer = json.loads(final)
    except ValueError:
        result.answer = final  # not JSON: fails the schema, so the run is failed
    return result
