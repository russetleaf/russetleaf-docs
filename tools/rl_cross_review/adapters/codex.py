# This program is licensed under the terms of the GNU General Public License v3.0.
"""The `codex` adapter: `codex exec --json`, its JSON Lines events read into a Result.

The OpenAI terms decision, answered B on 2027-01-01 (it replaces decision 5's answer C):
Codex on the OpenAI API, with a key of a project used only by `rl-cross-review`, under a monthly
hard spend limit, never on a ChatGPT sign-in. The command, run inside the bubblewrap confinement
(below):

  codex exec --json --output-schema <answer-v1.json> --ephemeral --sandbox read-only
             --skip-git-repo-check -C /work (the empty folder) -m <model>
             -c cli_auth_credentials_store="ephemeral" -c forced_login_method="api"
             -c project_doc_max_bytes=0 -c project_root_markers=[] -

Codex reads the diff from the prompt on standard input only; it never runs in the clone, so the
branch under review cannot give it instructions. What each part does, with the pages read on
2027-01-01:

  - `--output-schema`: "request a final response that conforms to a JSON Schema." (the
    non-interactive mode page); `rl-cross-review` validates the answer again (schema.py);
  - `--ephemeral`: "Use `--ephemeral` when you don't want to persist session rollout files to
    disk.";
  - `--sandbox read-only`: the default ("By default, `codex exec` runs in a read-only
    sandbox."), named so a configuration file cannot widen it;
  - `-C <empty folder>` and `--skip-git-repo-check`: the working folder is a new empty temporary
    folder, not the clone. "Codex requires commands to run inside a Git repository to prevent
    destructive changes." and the page allows `--skip-git-repo-check` "only if the environment
    is safe": the folder is empty and the sandbox read-only;
  - the project instructions: "Starting at the project root (typically the Git root), Codex
    walks down to your current working directory." and "If Codex cannot find a project root,
    it only checks the current directory." (learn.chatgpt.com/codex/agent-configuration/
    agents-md). The empty folder has no AGENTS.md and no `.git`; `project_root_markers=[]`
    makes Codex "skip searching parent directories" (the Advanced Config page); and
    `project_doc_max_bytes=0` loads no project instructions at all: Codex's source returns
    before any discovery when `config.project_doc_max_bytes == 0`
    (codex-rs/core/src/agents_md.rs, `load_project_instructions`, tag rust-v0.180.0);
  - the project configuration: Codex "loads every `.codex/config.toml` it finds" from the
    project root down, "only when the project is trusted"; the empty folder holds none;
  - the skills: "Codex scans `.agents/skills` in the current working directory, in the folder
    one level above it when you launch Codex inside a Git repository, and at the repository
    root." and the user scope is "`$HOME/.agents/skills`" (learn.chatgpt.com/codex/
    build-skills). The working folder is empty and outside any repository, and the child's HOME
    is the confinement's new empty home, so neither the clone's `.agents/skills` nor the
    operator's is found. The bundled system skills stay on: the page turns them off only "in the
    trusted `.codex/config.toml` for that project", and they come with Codex, not the branch;
  - the global instructions: Codex reads `AGENTS.override.md` or `AGENTS.md` "In your Codex home
    directory"; a `codex_home` holding either, or a `skills` folder, refuses the run;
  - the key: read from the GNOME keyring by `rl-cross-review` (the provider's `key_attributes`,
    the spec's decision 3, A) and set as CODEX_API_KEY in the child's environment alone ("set
    `CODEX_API_KEY` only for the Codex invocation that needs it", the non-interactive mode
    page). A provider that names no key, or a key missing from the keyring, refuses the run;
  - `forced_login_method="api"`: "Only allow ChatGPT login or only allow API key login." and
    "If the active credentials don't match the configured restrictions, Codex logs the user out
    and exits." (learn.chatgpt.com/docs/auth), so a ChatGPT sign-in is never used;
  - `cli_auth_credentials_store="ephemeral"`: "`ephemeral` keeps credentials in memory only for
    the current process" (the same page), so Codex writes the key to no file and no keyring
    entry;
  - `-`: "`codex exec -` forces" reading the prompt from standard input, so it is never on the
    command line.

What the read-only sandbox lets the model read is not on the pages read, so `codex exec` runs
inside the project's bubblewrap confinement (confine.py; the spec's decision 13, answered A on
2027-01-01): the empty temporary folder is the working folder `/work`, the home is a new empty
`/home/rl-cross-review`, and only these are mounted, each read-only: the Codex binary (at
CODEX_INSIDE; only the root-owned /usr/local/bin/codex, which neither its group nor others can
write, by the spec's decision 20, answered A on 2027-01-01), the answer schema (at
SCHEMA_INSIDE) and the Codex home at its own full path. The Codex home is read-only so that
nothing the model is steered to do can leave instructions, skills or settings in it for later
runs. No session bus reaches the confinement (the spec's decision 23, answered A on
2027-01-02, which supersedes decision 19's filtered bus): no bus socket is mounted, `/run/user`
is not mounted, and the child's environment holds neither DBUS_SESSION_BUS_ADDRESS nor
XDG_RUNTIME_DIR (NO_BUS_ENV), the variables a bus client would find the session bus by. With
the key in the child's environment and the credential store `ephemeral`, Codex needs no
keyring, so the Secret Service, which answers for every unlocked item, and the user's systemd
manager are both out of reach from inside. If the test run shows that Codex needs a session
bus to start, the run fails closed, and the fallback is decision 23's option C (xdg-dbus-proxy
with `--filter` and no `--talk`), put to the operator first. The control assumes a bus on a path
socket: the confinement shares the network namespace, where Linux keeps abstract sockets, so a
host bus address that names an abstract socket refuses the run (ABSTRACT_BUS_KEYS). Bubblewrap
or the binary missing refuses the run: the adapter never runs Codex outside the confinement. Until the provider's policy
table records, in `read_reach_checked`, where the spec holds the confinement's check on the
workstation (RealCodexConfinement, run with RL_CROSS_REVIEW_REQUIRE_BWRAP=1 once the AppArmor profile
of decision 18 is loaded), the adapter refuses to run.

The child's environment is ENV_KEEP less NO_BUS_ENV, CODEX_HOME (the provider's `codex_home`,
a folder used by nothing else, so no other Codex configuration or sign-in on the workstation is read), HOME (the
empty home inside) and CODEX_API_KEY. A `codex_home` holding `auth.json` (a stored sign-in or
key in plaintext) refuses the run.

The events: `thread.started`, `turn.started`, `turn.completed` with `usage`, `turn.failed`,
`item.*` and `error`. Codex's source (codex-rs/exec/src/exec_events.rs, rust-v0.180.0) gives
`usage` five counts, `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens`,
`output_tokens` and `reasoning_output_tokens`, and `turn.completed` always carries it, all zeros
when the backend reports nothing. All zeros is therefore read as usage not reported (tokens
None, with a notice), never as a run that cost nothing. The cost of a run is computed from the
counts and the provider's `prices` (the API's Standard prices per million tokens). The answer is the text of the last
`item.completed` whose item is an `agent_message`. No event names the model (the same source),
so `model_answered` is read only from a `model` field if a later version adds one, and is
otherwise None, which makes the run `unconfirmed-model` (the spec's rule). A failure whose
message speaks of a usage or spend limit is a refusal for the budget (`skipped-by-budget`): the
project's hard limit answers "a `429` error with the `project_spend_limit_exceeded` code"
(developers.openai.com/api/docs/guides/spend-limits); how Codex words it is not documented, so
USAGE_LIMIT is checked against the test run's record.
"""
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

from .. import confine
from . import AdapterError, Result, child_env, computed_cost, read_key

# Where the Codex binary and the answer schema are mounted inside the confinement.
CODEX_INSIDE = '/opt/rl-cross-review/codex'
# Decision 20, answered A: the only Codex binary the adapter runs, installed root-owned by the
# setup guide's Step 18 after its signature check; the tests point these at a stand-in.
CODEX_PATH = '/usr/local/bin/codex'
ROOT_UID = 0
SCHEMA_INSIDE = '/opt/rl-cross-review/answer-v1.json'

USAGE_LIMIT = re.compile(r'usage limit|hit your limit|quota|spend_limit_exceeded|spend limit|'
                         r'limit.{0,40}reset', re.I)
DEFAULT_TIMEOUT_SECONDS = 900
USAGE_FIELDS = {'input': 'input_tokens', 'cached_input': 'cached_input_tokens',
                'cache_write_input': 'cache_write_input_tokens', 'output': 'output_tokens',
                'reasoning': 'reasoning_output_tokens'}
# Files in the Codex home that would give every run instructions or skills.
HOME_INSTRUCTIONS = ('AGENTS.md', 'AGENTS.override.md', 'skills')
NO_USAGE = 'Codex reported no usage (all counts zero): the tokens are not known for this run.'
# Decision 23, answered A: the variables by which a bus client finds the session bus (its
# address, and the runtime folder that holds its default socket) are kept from Codex's child.
NO_BUS_ENV = ('DBUS_SESSION_BUS_ADDRESS', 'XDG_RUNTIME_DIR')
# The confinement shares the network namespace (`--share-net`), and Linux abstract sockets
# belong to the network namespace, not the file system, so a session bus on an abstract
# socket would stay reachable from inside however little is mounted. Decision 23's control
# holds for a bus on a path socket, Ubuntu 24.04's default at `$XDG_RUNTIME_DIR/bus`; a host
# address with `abstract=`, or `tmpdir=`, which older D-Bus versions served from an abstract
# socket on Linux, refuses the run.
ABSTRACT_BUS_KEYS = ('abstract', 'tmpdir')


def codex_home(settings):
    value = settings.get('codex_home')
    if not isinstance(value, str) or not value:
        raise AdapterError('the codex provider needs codex_home, a folder used only by '
                           'rl-cross-review')
    return Path(os.path.expanduser(value))


def preflight(settings, home):
    """Refuse a run before the read-reach check is recorded, or with a Codex home that is
    missing, holds a plaintext sign-in, or holds instructions or skills."""
    if not settings.get('read_reach_checked'):
        raise AdapterError('the policy does not record the check of the confinement around '
                           'codex exec on the workstation (read_reach_checked); the spec\'s '
                           'Tasks require it before the adapter is used (decision 13, A)')
    if not home.is_dir():
        raise AdapterError(f'the Codex home {home} does not exist; sign in from the setup guide')
    if (home / 'auth.json').exists():
        raise AdapterError(f'{home}/auth.json exists: a sign-in or key is stored there in '
                           'plaintext; the run is refused (the key is read from the keyring '
                           'for each run only)')
    found = [name for name in HOME_INSTRUCTIONS if (home / name).exists()]
    if found:
        raise AdapterError(f'the Codex home {home} holds {", ".join(found)}, which Codex would '
                           'add to every run; the run is refused')


def command(request):
    """Return `codex exec` as it runs inside the confinement."""
    return [CODEX_INSIDE, 'exec', '--json', '--output-schema', SCHEMA_INSIDE, '--ephemeral',
            '--sandbox', 'read-only', '--skip-git-repo-check', '-C', confine.WORKDIR,
            '-m', request.provider.model, '-c', 'cli_auth_credentials_store="ephemeral"',
            '-c', 'forced_login_method="api"', '-c', 'project_doc_max_bytes=0',
            '-c', 'project_root_markers=[]', '-']


def find_program(name, environ):
    """Return the resolved path of a program on the caller's PATH, or refuse the run."""
    found = shutil.which(name, path=environ.get('PATH', ''))
    if not found:
        raise AdapterError(f'{name} is not on the PATH; the codex adapter runs only inside '
                           'the bubblewrap confinement (decision 13, A)')
    return Path(found).resolve()


def find_codex(settings):
    """Return the real path of the Codex binary at CODEX_PATH if the policy names that path and
    it is a root-owned executable file that neither its group nor others can write, as
    rl-agent-gh checks its own gh binary, or refuse the run (decision 20, A)."""
    named = settings.get('codex_bin', CODEX_PATH)
    if named != CODEX_PATH:
        raise AdapterError(f'the policy names codex_bin {named}; the codex adapter runs only '
                           f'{CODEX_PATH}, installed root-owned by the setup guide '
                           '(decision 20, A)')
    real = os.path.realpath(CODEX_PATH)
    try:
        info = os.stat(real)
    except OSError:
        raise AdapterError(f'codex is not installed at {CODEX_PATH}') from None
    if not stat.S_ISREG(info.st_mode) or not os.access(real, os.X_OK):
        raise AdapterError(f'codex is not installed at {CODEX_PATH}')
    if info.st_uid != ROOT_UID or info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise AdapterError(f'{real} is not owned by root, or its group or others can write it; '
                           'the codex adapter runs only a root-owned binary (decision 20, A)')
    return Path(real)


def codex_env(environ, extra):
    """Return Codex's child environment: child_env, with no variable that leads to the session
    bus (NO_BUS_ENV; decision 23, A)."""
    env = child_env(environ, extra)
    for name in NO_BUS_ENV:
        env.pop(name, None)
    return env


def refuse_abstract_bus(environ):
    """Refuse the run when the host's session bus address names an abstract socket, which the
    shared network namespace would leave reachable from inside the confinement (decision 23's
    assumption: a bus on a path socket)."""
    address = environ.get('DBUS_SESSION_BUS_ADDRESS', '')
    for part in address.split(';'):
        transport, _, keys = part.partition(':')
        if transport.strip() != 'unix':
            continue
        names = {pair.partition('=')[0].strip() for pair in keys.split(',')}
        found = names.intersection(ABSTRACT_BUS_KEYS)
        if found:
            raise AdapterError(f'the session bus address names an abstract socket '
                               f'({", ".join(sorted(found))}=), which stays reachable inside the '
                               'confinement through the shared network namespace; the run is '
                               'refused (decision 23, A, assumes a bus on a path socket)')


def confined(request, workdir, home, environ):
    """Return the bubblewrap command that runs `codex exec` with only `workdir` visible, the
    binary, the schema and the Codex home mounted read-only, and no session bus socket."""
    binds = [(find_codex(request.provider.settings), CODEX_INSIDE),
             (Path(request.answer_schema).resolve(), SCHEMA_INSIDE),
             (home, home)]
    return confine.confinement(workdir, command(request), binds,
                               bwrap=str(find_program('bwrap', environ)))


def usage_tokens(usage):
    """Return the token counts, or None when Codex reported none (every count zero)."""
    def count(name):
        value = usage.get(name)
        return value if isinstance(value, int) and not isinstance(value, bool) else None
    tokens = {key: count(name) for key, name in USAGE_FIELDS.items()}
    if not any(tokens.values()):
        return None
    return tokens


def parse_events(text):
    """Return (final text, tokens, model named, failure messages, usage seen) from JSON Lines."""
    final, tokens, model, failures, events, usage_seen = None, None, None, [], 0, False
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
            usage_seen = True
            tokens = usage_tokens(event['usage'])
        elif kind in ('turn.failed', 'error'):
            error = event.get('error') if kind == 'turn.failed' else event
            message = error.get('message') if isinstance(error, dict) else None
            failures.append(message if isinstance(message, str) else kind)
    if events == 0:
        failures.append('codex printed no JSON events')
    return final, tokens, model, failures, usage_seen


def call(request):
    provider = request.provider
    environ = os.environ if request.environ is None else request.environ
    home = codex_home(provider.settings)
    preflight(provider.settings, home)
    home = home.resolve()
    if not provider.settings.get('key_attributes'):
        raise AdapterError('the codex provider names no key_attributes: Codex runs only on the '
                           'project\'s OpenAI API key from the keyring, never on a ChatGPT '
                           'sign-in (the OpenAI terms decision, B)')
    key = read_key(provider.settings, request.run)
    timeout = provider.settings.get('timeout_seconds', DEFAULT_TIMEOUT_SECONDS)
    refuse_abstract_bus(environ)
    with tempfile.TemporaryDirectory(prefix='rl-cross-review-codex-') as scratch:
        workdir = Path(scratch) / 'work'
        workdir.mkdir()
        argv = confined(request, workdir, home, environ)
        extra = {'CODEX_HOME': str(home), 'HOME': confine.SANDBOX_HOME, 'CODEX_API_KEY': key}
        try:
            completed = request.run(argv, input=request.prompt.as_text(), capture_output=True,
                                    text=True, env=codex_env(environ, extra), cwd=str(workdir),
                                    timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return Result(error=f'codex did not finish in {timeout} seconds')
        except OSError as error:
            return Result(error=f'codex could not run ({error.strerror or error})')
    final, tokens, model, failures, usage_seen = parse_events(completed.stdout)
    cost, source = computed_cost(tokens, provider.settings.get('prices'))
    result = Result(model_answered=model, tokens=tokens, cost_usd=cost, cost_source=source)
    if usage_seen and tokens is None:
        result.notices.append(NO_USAGE)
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
