# This program is licensed under the terms of the GNU General Public License v3.0.
"""The `http` adapter, engine `direct`: OpenAI-compatible chat completions, with no tools.

Decision 1, answered D (the project's own engine only) and decision 6, answered A (a local
open-weight model server used only by `rl-cross-review`). One POST to `<base_url>/chat/completions`
per call, with `rl-cross-review`'s prompt as the system message, the marked untrusted input as the
user message, and `response_format` set to the JSON schema of answer-v1.json in strict form. The
model has no tools at all.

A diff larger than the provider's `max_diff_bytes` is split file by file, one call per file,
and the findings merged into one answer; a part that fails (no answer, an answer that is not
JSON or fails the schema, a cut-off answer) is listed in `chunks_failed` and the run is
`partial`. When every part fails, the call fails, and the fallback order is tried. A refusal for
a usage limit in any part (HTTP 429 with `insufficient_quota`, or a message naming a quota or
usage limit) makes the whole run a refusal for the budget.

The URL is `rl-cross-review`'s own setting in its policy, so a vendor's API or a local server is
configuration. A plain `http://` URL is refused unless its host is the loopback address, since
the diff and any key would cross the network in clear text; redirects are not followed and no
proxy is used. A key, when the provider names `key_attributes`, is read from the keyring and
sent only in the Authorization header.

The usage: `usage.prompt_tokens`, `usage.prompt_tokens_details.cached_tokens`,
`usage.completion_tokens` and `usage.completion_tokens_details.reasoning_tokens`, where the
server reports them. `model_answered` is the response's `model`; parts that name different
models leave it None.
"""
import ipaddress
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .. import schema
from . import AdapterError, Result, add_tokens, computed_cost, read_key

DEFAULT_TIMEOUT_SECONDS = 600
DEFAULT_MAX_DIFF_BYTES = 60000
USAGE_LIMIT = re.compile(r'insufficient_quota|quota|usage limit', re.I)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def default_transport(url, headers, body, timeout):
    """POST `body` to `url`; return (status, response bytes). No proxy, no redirects."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(url, data=body, headers=headers, method='POST')
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def endpoint(base_url):
    """Return the chat completions URL, refusing clear text to any host but the loopback."""
    if not isinstance(base_url, str) or not base_url:
        raise AdapterError('the http provider needs base_url')
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        raise AdapterError(f'base_url {base_url} is not an http or https URL')
    if parsed.scheme == 'http':
        host = parsed.hostname
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host == 'localhost'
        if not loopback:
            raise AdapterError(f'base_url {base_url} is clear text to another host; use https')
    return base_url.rstrip('/') + '/chat/completions'


def body(provider, prompt, answer_schema):
    return json.dumps({
        'model': provider.model,
        'messages': [{'role': 'system', 'content': prompt.instructions},
                     {'role': 'user', 'content': prompt.content}],
        'response_format': {'type': 'json_schema',
                            'json_schema': {'name': 'rl_cross_review_answer', 'strict': True,
                                            'schema': answer_schema}},
        'temperature': 0,
    }).encode('utf-8')


def usage_tokens(usage):
    if not isinstance(usage, dict):
        return None

    def count(value):
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    prompt_details = usage.get('prompt_tokens_details') or {}
    completion_details = usage.get('completion_tokens_details') or {}
    return {'input': count(usage.get('prompt_tokens')),
            'cached_input': count(prompt_details.get('cached_tokens')),
            'cache_write_input': None,
            'output': count(usage.get('completion_tokens')),
            'reasoning': count(completion_details.get('reasoning_tokens'))}


def one_call(transport, url, headers, payload, timeout):
    """Return (answer or None, model, tokens, error or None, budget refusal or None)."""
    try:
        status, raw = transport(url, headers, payload, timeout)
    except (OSError, ValueError) as error:
        return None, None, None, f'the server could not be reached ({error})', None
    text = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw)
    if status != 200:
        if (status == 429 and USAGE_LIMIT.search(text)) or status == 402:
            return None, None, None, None, f'HTTP {status}: {text[:300]}'
        return None, None, None, f'HTTP {status}: {text[:300]}', None
    try:
        reply = json.loads(text)
        choice = reply['choices'][0]
        content = choice['message']['content']
    except (ValueError, KeyError, IndexError, TypeError):
        return None, None, None, 'the response is not a chat completion', None
    model = reply.get('model') if isinstance(reply.get('model'), str) else None
    tokens = usage_tokens(reply.get('usage'))
    if choice.get('finish_reason') == 'length':
        return None, model, tokens, 'the answer was cut off (finish_reason length)', None
    try:
        answer = json.loads(content)
    except (ValueError, TypeError):
        answer = content
    return answer, model, tokens, None, None


def call(request):
    provider = request.provider
    url = endpoint(provider.settings.get('base_url'))
    headers = {'Content-Type': 'application/json'}
    key = read_key(provider.settings, request.run)
    if key is not None:
        headers['Authorization'] = f'Bearer {key}'
    transport = request.transport or default_transport
    timeout = provider.settings.get('timeout_seconds', DEFAULT_TIMEOUT_SECONDS)
    limit = provider.settings.get('max_diff_bytes', DEFAULT_MAX_DIFF_BYTES)
    answer_schema = schema.load(request.answer_schema)
    whole = len(request.prompt.content.encode('utf-8')) <= limit or len(request.parts) < 2
    parts = [(None, request.prompt)] if whole else request.parts
    result, models, findings, not_reviewed, answered = Result(), set(), [], [], 0
    for path, prompt in parts:
        answer, model, tokens, error, refusal = one_call(
            transport, url, headers, body(provider, prompt, answer_schema), timeout)
        result.tokens = add_tokens(result.tokens, tokens)
        if model:
            models.add(model)
        if refusal:
            result.budget_refusal = f'the provider refused the run for a usage limit: {refusal}'
            return result
        if whole:
            if error:
                result.error = error
            else:
                result.answer = answer
            break
        if error or schema.errors(answer, answer_schema):
            result.chunks_failed.append(path or '(a part with no file name)')
            continue
        answered += 1
        findings.extend(answer['findings'])
        not_reviewed.extend(answer['files_not_reviewed'])
    if not whole:
        if answered == 0:
            result.error = f'every one of the {len(parts)} parts failed'
        else:
            result.answer = {'findings': findings, 'files_not_reviewed': not_reviewed}
        result.notices.append(f'The diff was split into {len(parts)} parts, one per file.')
    result.model_answered = models.pop() if len(models) == 1 else None
    result.cost_usd, result.cost_source = computed_cost(result.tokens,
                                                        provider.settings.get('prices'))
    return result
