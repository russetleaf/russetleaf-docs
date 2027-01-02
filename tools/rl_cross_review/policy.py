# This program is licensed under the terms of the GNU General Public License v3.0.
"""The scope policy: read only from the installed copy, checked, and applied.

Decision 12, answered B on 2027-01-01: `rl-cross-review` reads `policy.toml` only from the installed
copy, `~/.local/lib/rl-cross-review/policy.toml`, which the setup script installs read-only; never
from the base branch, the branch under review or a path on the command line, so no change can
set the policy that judges it. INSTALLED_POLICY is the only path the command uses; the tests
pass another path to load() as a Python argument, and the command line has no option for it.

The file (the source copy is tools/rl_cross_review/policy.toml):
  - `tier`: `small`, `standard` or `full` (the spec's tier table; decision 7 answered A,
    `standard`);
  - `owner` and `repositories`: the clones a run is allowed in, by their `origin` remote
    (decision 4, answered A: the four public repositories);
  - `provider`: the main provider's name; `fallback`: the names tried in order when it fails
    (the provider evaluation's decision 4, answered B: an open-weight adapter first, then
    Claude). An `anthropic` provider is never the main one and never comes before an
    open-weight one;
  - `[providers.<name>]`: `adapter` (`codex` or `http`), `vendor`, `model`,
    `model_family`, `evaluation` (where the AI provider evaluation procedure's record for it
    is), and the adapter's own settings (adapters/*.py). A provider with no `model` or no
    `evaluation` is not usable: as the main provider the run is refused, and in the fallback
    order it is passed over with a notice ("What rl-cross-review never does": it "never calls a
    provider that has not passed the AI provider evaluation procedure").

The check of the installed copy against `main` (the spec's Tasks; reported on the `Pace:` line
by the ledger's owner, not here) compares the installed file's bytes with
`git show origin/main:tools/rl_cross_review/policy.toml` in a `russetleaf-docs` clone, as fresh as
that clone's last fetch; this module fetches nothing.
"""
import re
import tomllib
from pathlib import Path
from typing import NamedTuple

from . import changes

INSTALLED_DIR = Path.home() / '.local' / 'lib' / 'rl-cross-review'
INSTALLED_POLICY = INSTALLED_DIR / 'policy.toml'
SOURCE_PATH = 'tools/rl_cross_review/policy.toml'
TIERS = ('small', 'standard', 'full')
ADAPTERS = ('codex', 'http')
OPEN_WEIGHT, ANTHROPIC = 'open-weight', 'anthropic'
NAME = re.compile(r'[a-z0-9][a-z0-9-]*')
REMOTE = re.compile(r'^(?:git@github\.com:|ssh://git@github\.com/)'
                    r'(?P<owner>[A-Za-z0-9_.-]+)/(?P<name>[A-Za-z0-9_.-]+?)(?:\.git)?/?$')


class PolicyError(Exception):
    """A policy file that is missing, unreadable or inconsistent; the run is refused."""


class Provider(NamedTuple):
    name: str
    adapter: str
    vendor: str
    model: str
    model_family: str
    evaluation: str
    settings: dict

    @property
    def usable(self):
        return bool(self.model) and bool(self.evaluation)

    def unusable_reason(self):
        missing = [field for field in ('model', 'evaluation') if not getattr(self, field)]
        return f'provider {self.name} has no {" and no ".join(missing)} in the policy'


class Policy(NamedTuple):
    tier: str
    owner: str
    repositories: tuple
    provider: Provider
    fallback: tuple
    path: Path


def load(path=INSTALLED_POLICY):
    """Return the Policy in `path` (the installed copy unless a test passes another)."""
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding='utf-8'))
    except OSError as error:
        raise PolicyError(f'the installed policy {path} could not be read ({error}); run '
                          'scripts/workstation/setup-ubuntu.sh to install it') from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise PolicyError(f'the policy {path} is not valid TOML ({error})') from None
    return parse(data, path)


def parse(data, path):
    tier = data.get('tier')
    if tier not in TIERS:
        raise PolicyError(f'tier must be one of {", ".join(TIERS)}')
    owner = data.get('owner')
    repositories = data.get('repositories')
    if not isinstance(owner, str) or not owner:
        raise PolicyError('owner is missing')
    if (not isinstance(repositories, list) or not repositories
            or not all(isinstance(name, str) and name for name in repositories)):
        raise PolicyError('repositories must be a list of repository names')
    table = data.get('providers')
    if not isinstance(table, dict) or not table:
        raise PolicyError('no [providers.<name>] tables')
    providers = {name: provider(name, value) for name, value in table.items()}
    main = data.get('provider')
    if main not in providers:
        raise PolicyError(f'provider {main!r} has no [providers.{main}] table')
    fallback = data.get('fallback', [])
    if not isinstance(fallback, list) or not all(name in providers for name in fallback):
        raise PolicyError('every fallback must name a [providers.<name>] table')
    if main in fallback or len(set(fallback)) != len(fallback):
        raise PolicyError('the fallback order repeats a provider or names the main one')
    if providers[main].model_family == ANTHROPIC:
        raise PolicyError("an anthropic provider (the writer's family) is never the main "
                          'provider (the provider evaluation, decision 5, answered B)')
    families = [providers[name].model_family for name in fallback]
    if ANTHROPIC in families and OPEN_WEIGHT in families[families.index(ANTHROPIC):]:
        raise PolicyError('an open-weight fallback must come before any anthropic one (the '
                          'provider evaluation, decision 4, answered B)')
    return Policy(tier, owner, tuple(repositories), providers[main],
                  tuple(providers[name] for name in fallback), path)


def provider(name, value):
    if not NAME.fullmatch(name) or not isinstance(value, dict):
        raise PolicyError(f'[providers.{name}] is not a provider table')
    fields = {}
    for field in ('adapter', 'vendor', 'model', 'model_family', 'evaluation'):
        item = value.get(field, '')
        if not isinstance(item, str):
            raise PolicyError(f'[providers.{name}] {field} must be text')
        fields[field] = item
    if fields['adapter'] not in ADAPTERS:
        raise PolicyError(f'[providers.{name}] adapter must be one of {", ".join(ADAPTERS)}')
    if not fields['vendor'] or not fields['model_family']:
        raise PolicyError(f'[providers.{name}] needs vendor and model_family')
    settings = {key: item for key, item in value.items() if key not in fields}
    return Provider(name, fields['adapter'], fields['vendor'], fields['model'],
                    fields['model_family'], fields['evaluation'], settings)


def decide(change_class, tier):
    """Return (run, rule): whether the tier reviews a change of this class, and the rule."""
    if change_class.production:
        return True, f'tier {tier}: production changes are reviewed in every tier'
    if tier == 'small':
        return False, f'tier small: a {change_class.kind} change that is not production is skipped'
    if tier == 'standard' and change_class.kind == 'docs':
        return False, 'tier standard: a docs change that is not production is skipped'
    return True, f'tier {tier}: a {change_class.kind} change is reviewed'


def repository(clone):
    """Return (owner, name) of the clone's `origin`, which must be a GitHub SSH address."""
    url = changes.git(clone, 'remote', 'get-url', 'origin').strip()
    match = REMOTE.match(url)
    if not match:
        raise PolicyError(f'the clone\'s origin ({url}) is not a GitHub SSH address')
    return match['owner'], match['name']


def require_allowed(policy, owner, name):
    """Refuse a clone outside the policy's repository list (decision 4, answered A)."""
    if owner != policy.owner or name not in policy.repositories:
        raise PolicyError(f'{owner}/{name} is not on the policy\'s repository list '
                          f'({", ".join(policy.repositories)}); the run is refused')


def check_installed(docs_clone, installed=INSTALLED_POLICY):
    """Return (matches, segment): whether the installed policy is `main`'s, and a short text for
    the `Pace:` line when it is not (None when it is)."""
    try:
        main = changes.git(docs_clone, 'show', f'origin/main:{SOURCE_PATH}')
    except changes.ChangeError as error:
        return False, f'verify policy unchecked ({error})'
    try:
        local = Path(installed).read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return False, 'verify policy not installed'
    if local != main:
        return False, 'verify policy differs from main'
    return True, None
