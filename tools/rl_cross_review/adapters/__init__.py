# This program is licensed under the terms of the GNU General Public License v3.0.
"""The adapter interface: one call to one provider, returning an AdapterResult.

Every adapter takes a Request and returns a Result; `rl-cross-review` itself owns everything else
(the class, the policy, the schema, the output). Nothing outside an adapter knows a vendor's
name. Every adapter runs its child with an environment built from ENV_KEEP and nothing else, so
no GitHub token (GH_TOKEN, GITHUB_TOKEN) or other credential of the caller reaches it (the
spec: "Every adapter runs with no GitHub token in its environment"); a provider credential, when
one is needed, is added to that child's environment alone, never to a command line or a file.
"""
import subprocess
from dataclasses import dataclass, field
from typing import Callable, Optional

# The variables a child keeps: the search path, the locale, the home, and the session bus the
# OS keyring (Secret Service) is reached through; the codex adapter drops the bus's two
# (codex.NO_BUS_ENV; decision 23, answered A).
ENV_KEEP = ('PATH', 'HOME', 'LANG', 'LC_ALL', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS')
KEY_TIMEOUT_SECONDS = 30
TOKEN_KEYS = ('input', 'cached_input', 'cache_write_input', 'output', 'reasoning')


class AdapterError(Exception):
    """A provider setting the adapter cannot use; the run is refused."""


@dataclass
class Request:
    clone: str                 # the clone, the working folder of a command-line adapter
    prompt: object             # a prompt.Prompt for the whole diff
    parts: list                # [(path, Prompt)] one per file, for a split (HTTP adapter)
    provider: object           # a policy.Provider
    answer_schema: str         # the path of schema/answer-v1.json
    run: Callable = subprocess.run          # replaced by the tests; never a real provider
    transport: Optional[Callable] = None    # the HTTP adapter's transport, replaced by tests
    environ: Optional[dict] = None          # the caller's environment (default os.environ)


@dataclass
class Result:
    answer: Optional[dict] = None        # the model's answer, not yet validated
    model_answered: Optional[str] = None
    tokens: Optional[dict] = None        # TOKEN_KEYS; None when the provider reported none
    credits: Optional[float] = None
    cost_usd: Optional[float] = None
    cost_source: str = 'unknown'
    budget_refusal: Optional[str] = None  # the provider's refusal for a usage limit
    error: Optional[str] = None           # the call failed; the fallback order is tried
    chunks_failed: list = field(default_factory=list)
    notices: list = field(default_factory=list)


def child_env(environ, extra=None):
    """Return the environment for an adapter's child: ENV_KEEP from `environ`, plus `extra`."""
    env = {key: environ[key] for key in ENV_KEEP if key in environ}
    env.update(extra or {})
    return env


def add_tokens(total, tokens):
    """Return the sum of two token dicts (either may be None)."""
    if tokens is None:
        return total
    if total is None:
        return dict(tokens)
    return {key: (None if total.get(key) is None and tokens.get(key) is None
                  else (total.get(key) or 0) + (tokens.get(key) or 0))
            for key in TOKEN_KEYS}


def computed_cost(tokens, prices):
    """Return (cost, source) from tokens and a price table in dollars per million tokens
    (`input`, `cached_input`, `output`); reasoning tokens are billed as output, and cached input
    is taken out of input. Without a table or tokens, (None, 'unknown')."""
    if not tokens or not isinstance(prices, dict) or not prices:
        return None, 'unknown'
    try:
        cached = tokens.get('cached_input') or 0
        fresh = max((tokens.get('input') or 0) - cached, 0)
        output = (tokens.get('output') or 0) + (tokens.get('reasoning') or 0)
        cost = (fresh * prices['input'] + cached * prices.get('cached_input', prices['input'])
                + output * prices['output']) / 1_000_000
    except (KeyError, TypeError):
        return None, 'unknown'
    return round(cost, 6), 'computed'


def read_key(settings, run=subprocess.run):
    """Return a provider key from the OS keyring with `secret-tool lookup`, by the attributes in
    the provider's `key_attributes` (a list of name and value pairs flattened), or None when the
    provider names none. The key is returned to the caller only, never printed or logged."""
    attributes = settings.get('key_attributes')
    if not attributes:
        return None
    if (not isinstance(attributes, list) or len(attributes) % 2
            or not all(isinstance(item, str) and item for item in attributes)):
        raise AdapterError('key_attributes must be a list of attribute names and values')
    try:
        result = run(['secret-tool', 'lookup', *attributes], capture_output=True, text=True,
                     stdin=subprocess.DEVNULL, timeout=KEY_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AdapterError(f'the keyring could not be read ({type(error).__name__})') from None
    key = result.stdout.strip() if result.returncode == 0 else ''
    if not key:
        raise AdapterError('the provider key is not in the keyring')
    return key


def get(name):
    """Return the adapter module for `name`."""
    from . import codex, http
    return {'codex': codex, 'http': http}[name]
