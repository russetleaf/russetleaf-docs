# This program is licensed under the terms of the GNU General Public License v3.0.
"""The `kiro` adapter (a skeleton): `kiro-cli` headless, inside a bubblewrap confinement.

Built only as far as the confinement and the parsing; no policy names a Kiro provider, since
decision 5, answered C, made Codex the pilot, and the Kiro adapter is used only if a Kiro month
is chosen. Before it is used: AWS confirms that a wrapper that runs `kiro-cli` is a native
interface under the FAQ's ban on "third-party automation harnesses" (the spec, Adapters), and a
run on the real account checks that `kiro-cli` works with an empty home and that `--sandbox`
can start inside the confinement.

The command (kiro.dev/docs/cli/headless, read 2027-01-01):

  kiro-cli chat --v3 --sandbox --no-interactive --trust-tools=read_file,grep_search --model <id>

with the prompt on standard input ("Requires a non-empty instruction, either as a positional
argument or via piped stdin"), in text mode, since "With `--output-format stream-json`, Kiro
does not print the line" of credits.

The confinement (decision 11, answered A): bubblewrap with every namespace but the network's
unshared, a new empty home directory on a tmpfs, the clone mounted read-only as the working
folder, `/usr` read-only for the system's programs and libraries, `/etc` read-only for name
resolution and certificates, the `kiro-cli` binary alone mounted read-only, and no other part of
the operator's home. The environment of the bubblewrap process holds only PATH, HOME, LANG and
the key (KIRO_API_KEY, from the keyring by the provider's `key_attributes`); bubblewrap passes
it to `kiro-cli`, so the key is never on bubblewrap's command line, where `/proc` would show it.

The answer: Kiro documents no schema for it, so the prompt asks for one JSON object and the
last JSON object in the text output is taken. The credits: the stderr line "▸ Credits: 0.42 •
Time: 12s". The model: Kiro documents no record of the model that answered ("If Kiro cannot set
the requested model, it writes a warning to stderr and continues the run."), so
`model_answered` is always None and every run is `unconfirmed-model`, as the spec says.
"""
import json
import os
import re
import subprocess
from pathlib import Path

from . import AdapterError, Result, read_key

SANDBOX_HOME = '/home/rl-verify'
WORKDIR = '/work'
KIRO_IN_SANDBOX = '/opt/kiro/kiro-cli'
CREDITS = re.compile(r'Credits:\s*([0-9]+(?:\.[0-9]+)?)')
DEFAULT_TIMEOUT_SECONDS = 900


def system_mounts():
    """Return bubblewrap arguments for the read-only system: /usr, /etc, and the top-level
    folders merged into /usr (symbolic links on a merged-/usr system, bound otherwise)."""
    args = ['--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc']
    for name in ('bin', 'lib', 'lib64', 'sbin'):
        top = Path('/') / name
        if top.is_symlink():
            args += ['--symlink', os.readlink(top), str(top)]
        elif top.is_dir():
            args += ['--ro-bind', str(top), str(top)]
    return args


def confinement(clone, inner, binds=()):
    """Return the bubblewrap command that runs `inner` with only the clone visible.

    `binds` are extra (source, target) files mounted read-only, such as the kiro-cli binary."""
    args = ['bwrap', '--unshare-all', '--share-net', '--die-with-parent', '--new-session',
            *system_mounts(), '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp',
            '--tmpfs', '/home', '--dir', SANDBOX_HOME, '--setenv', 'HOME', SANDBOX_HOME,
            '--ro-bind', str(Path(clone).resolve()), WORKDIR, '--chdir', WORKDIR]
    for source, target in binds:
        args += ['--ro-bind', str(source), str(target)]
    return args + ['--', *inner]


def kiro_command(model):
    return [KIRO_IN_SANDBOX, 'chat', '--v3', '--sandbox', '--no-interactive',
            '--trust-tools=read_file,grep_search', '--model', model]


def last_json_object(text):
    """Return the last top-level JSON object in `text` (not one nested in it), or None."""
    decoder, found, index = json.JSONDecoder(), None, 0
    while (index := text.find('{', index)) != -1:
        try:
            value, end = decoder.raw_decode(text, index)
        except ValueError:
            index += 1
            continue
        found, index = value, end
    return found


def credits(stderr):
    matches = CREDITS.findall(stderr)
    return float(matches[-1]) if matches else None


def call(request):
    provider = request.provider
    binary = Path(os.path.expanduser(provider.settings.get('kiro_bin', '~/.local/bin/kiro-cli')))
    if not binary.is_file():
        raise AdapterError(f'kiro-cli is not at {binary}')
    key = read_key(provider.settings, request.run)
    if key is None:
        raise AdapterError('the kiro provider needs key_attributes naming its keyring item')
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': SANDBOX_HOME,
           'KIRO_API_KEY': key}
    argv = confinement(request.clone, kiro_command(provider.model),
                       [(binary.resolve(), KIRO_IN_SANDBOX)])
    timeout = provider.settings.get('timeout_seconds', DEFAULT_TIMEOUT_SECONDS)
    try:
        completed = request.run(argv, input=request.prompt.as_text(), capture_output=True,
                                text=True, env=env, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return Result(error=f'kiro-cli did not finish in {timeout} seconds')
    except OSError as error:
        return Result(error=f'bubblewrap could not run ({error.strerror or error})')
    result = Result(credits=credits(completed.stderr))
    result.notices.append('Kiro names no model that answered; the run is unconfirmed-model.')
    if completed.returncode != 0:
        result.error = f'kiro-cli exited {completed.returncode}: {completed.stderr.strip()[-300:]}'
        return result
    answer = last_json_object(completed.stdout)
    result.answer = answer if answer is not None else completed.stdout
    return result
