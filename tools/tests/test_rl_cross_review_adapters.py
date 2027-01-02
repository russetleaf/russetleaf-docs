#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for the rl-cross-review adapters and the confinement. No provider, network or keyring is
reached: the codex command is replaced by a recorder answering from recorded JSON Lines, the
HTTP transport by a function, and `secret-tool` by the same recorder."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from rl_cross_review_helpers import (FIXTURES, KEY_ATTRIBUTES, TEST_KEY, Recorder,
                                     codex_installed_at, fake_programs)
from rl_cross_review import adapters, busproxy, confine, policy, prompt, schema
from rl_cross_review.adapters import codex, http

ENVIRON = {'PATH': '/usr/bin', 'HOME': '/home/test', 'GH_TOKEN': 'gh-secret',
           'GITHUB_TOKEN': 'gh-secret-2', 'OPENAI_API_KEY': 'other', 'LANG': 'C.UTF-8',
           'DBUS_SESSION_BUS_ADDRESS': 'unix:path=/run/user/1000/bus'}
PROMPT = prompt.Prompt('Review the change.', 'UNTRUSTED DIFF content')
ANSWER = {'findings': [{'file': 'a.py', 'start_line': 1, 'end_line': 1, 'severity': 'low',
                        'category': 'style', 'claim': 'x', 'quotes': []}],
          'files_not_reviewed': []}


def provider(adapter, model='gpt-6.2-sol', family='openai', **settings):
    return policy.Provider('p', adapter, 'vendor', model, family, 'record.md', settings)


def keyed(run):
    """Wrap a stand-in for subprocess.run so a `secret-tool lookup` gets TEST_KEY."""
    def wrapped(argv, **kwargs):
        if list(argv[:2]) == ['secret-tool', 'lookup']:
            return Recorder()(argv, **kwargs)
        return run(argv, **kwargs)
    return wrapped


def request(prov, run=None, transport=None, parts=None, clone='/clone', environ=None,
            popen=subprocess.Popen):
    return adapters.Request(clone=clone, prompt=PROMPT, parts=parts or [], provider=prov,
                            answer_schema=str(schema.ANSWER_SCHEMA),
                            run=run or Recorder(), transport=transport,
                            environ=ENVIRON if environ is None else environ, popen=popen)


class Shared(unittest.TestCase):
    def test_child_env_keeps_no_token(self):
        env = adapters.child_env(ENVIRON, {'CODEX_HOME': '/h'})
        self.assertNotIn('GH_TOKEN', env)
        self.assertNotIn('GITHUB_TOKEN', env)
        self.assertNotIn('OPENAI_API_KEY', env)
        self.assertEqual(env['CODEX_HOME'], '/h')

    def test_computed_cost(self):
        tokens = {'input': 1_000_000, 'cached_input': 500_000, 'output': 100_000,
                  'reasoning': 100_000}
        prices = {'input': 2.0, 'cached_input': 0.1, 'output': 10.0}
        self.assertEqual(adapters.computed_cost(tokens, prices), (3.05, 'computed'))
        self.assertEqual(adapters.computed_cost(tokens, None), (None, 'unknown'))

    def test_read_key_uses_attributes_never_the_secret_on_a_command_line(self):
        run = Recorder(key='the-key')
        self.assertEqual(adapters.read_key({'key_attributes': ['service', 'rl-cross-review']}, run),
                         'the-key')
        self.assertEqual(run.key_calls[0][0],
                         ['secret-tool', 'lookup', 'service', 'rl-cross-review'])
        self.assertIsNone(adapters.read_key({}, run))
        with self.assertRaises(adapters.AdapterError):
            adapters.read_key({'key_attributes': ['service']}, run)
        with self.assertRaises(adapters.AdapterError):
            adapters.read_key({'key_attributes': ['a', 'b']}, Recorder(key=None))


class ProxyRecorder:
    """subprocess.Popen, keeping each process it starts so a test can check it was stopped."""
    def __init__(self):
        self.started = []

    def __call__(self, *args, **kwargs):
        process = subprocess.Popen(*args, **kwargs)
        self.started.append(process)
        return process


class Codex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / 'codex-home'
        self.home.mkdir()
        self.bin = Path(self.tmp.name) / 'bin'
        self.environ = fake_programs(self.bin, ENVIRON)
        codex_installed_at(self, self.bin / 'codex')

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, prov, run=None, **kwargs):
        kwargs.setdefault('environ', self.environ)
        return request(prov, run, **kwargs)

    def call(self, fixture, returncode=0, **settings):
        run = Recorder(fixture=fixture, returncode=returncode)
        settings.setdefault('read_reach_checked', 'spec record')
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        **settings)
        return codex.call(self.request(prov, run)), run

    def inner(self, argv):
        """Return the command bubblewrap runs, after its `--`."""
        return argv[argv.index('--') + 1:]

    def binds(self, argv):
        """Return the (source, target) pairs of every --ro-bind in bubblewrap's arguments."""
        outer = argv[:argv.index('--')]
        return [(outer[i + 1], outer[i + 2]) for i, arg in enumerate(outer) if arg == '--ro-bind']

    def test_reviewed_fixture(self):
        result, run = self.call('codex-reviewed.jsonl')
        self.assertIsNone(result.error)
        self.assertEqual(schema.validate_answer(result.answer), [])
        self.assertEqual(result.tokens, {'input': 24763, 'cached_input': 24448,
                                         'cache_write_input': 315, 'output': 122,
                                         'reasoning': 64})
        self.assertIsNone(result.model_answered)  # no event names the model
        self.assertEqual(result.cost_source, 'unknown')  # no price table
        priced, _ = self.call('codex-reviewed.jsonl',
                              prices={'input': 2.0, 'cached_input': 0.1, 'output': 10.0})
        self.assertEqual(priced.cost_source, 'computed')  # the API's prices, from the tokens
        self.assertEqual(priced.cost_usd, round((315 * 2.0 + 24448 * 0.1 + 186 * 10.0) / 1e6, 6))

    def test_all_zero_usage_is_not_reported_never_free(self):
        result, _ = self.call('codex-no-usage.jsonl')
        self.assertIsNone(result.tokens)
        self.assertIn(codex.NO_USAGE, result.notices)
        self.assertEqual(result.answer, {'findings': [], 'files_not_reviewed': []})

    def test_the_command_and_its_environment(self):
        _, run = self.call('codex-reviewed.jsonl')
        outer, kwargs = run.calls[0]
        argv = self.inner(outer)
        self.assertEqual(argv[:3], [codex.CODEX_INSIDE, 'exec', '--json'])
        for flag in ('--ephemeral', '--output-schema', '-m', '--skip-git-repo-check'):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index('--output-schema') + 1], codex.SCHEMA_INSIDE)
        self.assertEqual(argv[argv.index('-C') + 1], confine.WORKDIR)
        self.assertEqual(argv[argv.index('--sandbox') + 1], 'read-only')
        for setting in ('cli_auth_credentials_store="ephemeral"', 'forced_login_method="api"',
                        'project_doc_max_bytes=0', 'project_root_markers=[]'):
            self.assertEqual(argv[argv.index(setting) - 1], '-c')
        self.assertEqual(argv[-1], '-')
        self.assertNotIn(PROMPT.content, ' '.join(argv))  # the prompt goes on stdin
        self.assertIn(PROMPT.content, kwargs['input'])
        env = kwargs['env']
        self.assertEqual(env['CODEX_HOME'], str(self.home.resolve()))
        self.assertEqual(env['HOME'], confine.SANDBOX_HOME)
        for name in ('GH_TOKEN', 'GITHUB_TOKEN', 'OPENAI_API_KEY'):
            self.assertNotIn(name, env)
        self.assertEqual(env['CODEX_API_KEY'], TEST_KEY)  # the OpenAI terms decision, B

    def test_codex_runs_only_inside_the_confinement(self):
        """Decision 13, A: bubblewrap with an empty working folder, a new empty home, and only
        the binary, the schema, the Codex home and the bus socket mounted, each read-only."""
        _, run = self.call('codex-reviewed.jsonl')
        outer, _ = run.calls[0]
        text = ' '.join(outer)
        self.assertEqual(outer[0], str((self.bin / 'bwrap').resolve()))
        for flag in ('--unshare-all', '--die-with-parent', '--new-session'):
            self.assertIn(flag, outer)
        self.assertIn('--tmpfs /home', text)
        self.assertIn(f'--setenv HOME {confine.SANDBOX_HOME}', text)
        self.assertNotIn('--bind ', text)  # nothing is mounted writable
        home = str(self.home.resolve())
        binds = self.binds(outer)
        for pair in ((str((self.bin / 'codex').resolve()), codex.CODEX_INSIDE),
                     (str(schema.ANSWER_SCHEMA.resolve()), codex.SCHEMA_INSIDE),
                     (home, home)):
            self.assertIn(pair, binds)
        # Decision 19, A: the bus's socket path inside is the filter's socket, never the real one
        bus = [source for source, target in binds if target == '/run/user/1000/bus']
        self.assertEqual(len(bus), 1)
        self.assertTrue(bus[0].startswith(tempfile.gettempdir()))
        self.assertNotIn('/run/user/1000/bus', [source for source, _ in binds])
        workdir = [source for source, target in binds if target == confine.WORKDIR]
        self.assertEqual(len(workdir), 1)
        self.assertTrue(workdir[0].startswith(tempfile.gettempdir()))
        self.assertNotIn(self.tmp.name + '/', workdir[0] + '/')  # not the clone or the home
        allowed = {'/usr', '/etc', '/lib', '/lib64', '/bin', '/sbin', confine.WORKDIR,
                   codex.CODEX_INSIDE, codex.SCHEMA_INSIDE, home, '/run/user/1000/bus'}
        allowed.update(target for _, target in binds if target.startswith('/run/'))
        self.assertEqual({target for _, target in binds} - allowed, set())

    def test_codex_runs_in_an_empty_folder_never_the_clone(self):
        seen = {}

        def run(argv, **kwargs):
            workdir = Path(dict((t, s) for s, t in self.binds(argv))[confine.WORKDIR])
            seen.update(workdir=workdir, cwd=kwargs['cwd'], entries=list(workdir.iterdir()))
            return Recorder(fixture='codex-reviewed.jsonl').answer
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='x')
        codex.call(self.request(prov, keyed(run), clone=self.tmp.name))
        self.assertNotEqual(seen['workdir'], Path(self.tmp.name).resolve())
        self.assertEqual(str(seen['workdir']), seen['cwd'])
        self.assertEqual(seen['entries'], [])
        self.assertFalse(seen['workdir'].exists())  # removed after the run

    def test_no_bubblewrap_refuses_the_run(self):
        (self.bin / 'bwrap').unlink()
        with self.assertRaisesRegex(adapters.AdapterError, 'bwrap is not on the PATH'):
            self.call('codex-reviewed.jsonl')

    def test_no_codex_binary_refuses_the_run(self):
        (self.bin / 'codex').unlink()
        with self.assertRaisesRegex(adapters.AdapterError, 'codex is not installed at'):
            self.call('codex-reviewed.jsonl')

    def test_only_the_root_owned_binary_runs(self):
        """Decision 20, A: the adapter runs only the binary at its one path, owned by root and
        not writable by its group or others."""
        with self.assertRaisesRegex(adapters.AdapterError, 'runs only'):
            self.call('codex-reviewed.jsonl', codex_bin=str(Path.home() / '.local/bin/codex'))
        binary = self.bin / 'codex'
        binary.chmod(0o775)
        with self.assertRaisesRegex(adapters.AdapterError, 'group or others can write'):
            self.call('codex-reviewed.jsonl')
        binary.chmod(0o757)
        with self.assertRaisesRegex(adapters.AdapterError, 'group or others can write'):
            self.call('codex-reviewed.jsonl')
        binary.chmod(0o755)
        with mock.patch.object(codex, 'ROOT_UID', os.getuid() + 1):
            with self.assertRaisesRegex(adapters.AdapterError, 'not owned by root'):
                self.call('codex-reviewed.jsonl')
        binary.chmod(0o644)
        with self.assertRaisesRegex(adapters.AdapterError, 'codex is not installed at'):
            self.call('codex-reviewed.jsonl')

    def test_a_link_to_a_writable_binary_is_refused(self):
        target = Path(self.tmp.name) / 'writable-codex'
        target.write_text('#!/bin/sh\nexit 99\n')
        target.chmod(0o777)
        link = self.bin / 'codex'
        link.unlink()
        link.symlink_to(target)
        with self.assertRaisesRegex(adapters.AdapterError, 'group or others can write'):
            self.call('codex-reviewed.jsonl')

    def test_the_policy_names_the_root_owned_path(self):
        import tomllib
        with (Path(codex.__file__).parents[1] / 'policy.toml').open('rb') as handle:
            installed = tomllib.load(handle)
        self.assertEqual(installed['providers']['codex']['codex_bin'], '/usr/local/bin/codex')

    def test_the_bus_is_filtered_to_the_secret_service(self):
        """Decision 19, A: xdg-dbus-proxy filters the real bus to org.freedesktop.secrets,
        listening on the socket mounted inside, and is stopped after the run."""
        popen = ProxyRecorder()
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='spec record')
        run = Recorder(fixture='codex-reviewed.jsonl')
        result = codex.call(self.request(prov, run, popen=popen))
        self.assertIsNone(result.error)
        argv = (self.bin / 'xdg-dbus-proxy.args').read_text().splitlines()
        self.assertTrue(argv[0].startswith('--fd='))
        self.assertEqual(argv[1], 'unix:path=/run/user/1000/bus')
        self.assertEqual(argv[3:], ['--filter', '--talk=org.freedesktop.secrets'])
        outer, _ = run.calls[0]
        self.assertIn((argv[2], '/run/user/1000/bus'), self.binds(outer))
        self.assertEqual(len(popen.started), 1)
        self.assertIsNotNone(popen.started[0].returncode)  # stopped, not left behind

    def test_the_proxy_is_stopped_when_the_run_fails(self):
        popen = ProxyRecorder()
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='spec record')

        def boom(*args, **kwargs):
            raise OSError(8, 'Exec format error')
        result = codex.call(self.request(prov, keyed(boom), popen=popen))
        self.assertIn('codex could not run', result.error)
        self.assertIsNotNone(popen.started[0].returncode)

        def slow(*args, **kwargs):
            raise subprocess.TimeoutExpired('bwrap', 1)
        result = codex.call(self.request(prov, keyed(slow), popen=popen))
        self.assertIn('did not finish', result.error)
        self.assertEqual(len(popen.started), 2)
        self.assertIsNotNone(popen.started[1].returncode)

    def test_no_proxy_refuses_the_run(self):
        (self.bin / 'xdg-dbus-proxy').unlink()
        with self.assertRaisesRegex(adapters.AdapterError, 'xdg-dbus-proxy is not on the PATH'):
            self.call('codex-reviewed.jsonl')

    def test_a_proxy_that_does_not_start_refuses_the_run(self):
        proxy = self.bin / 'xdg-dbus-proxy'
        proxy.write_text('#!/bin/sh\necho "cannot connect to the bus" >&2\nexit 1\n')
        run = Recorder(fixture='codex-reviewed.jsonl')
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='spec record')
        with self.assertRaisesRegex(adapters.AdapterError,
                                    'did not become ready: cannot connect to the bus'):
            codex.call(self.request(prov, run))
        self.assertEqual(run.calls, [])  # codex never ran

    def test_a_silent_proxy_is_stopped_and_refuses_the_run(self):
        proxy = self.bin / 'xdg-dbus-proxy'
        proxy.write_text(f'#!{sys.executable}\nimport time\ntime.sleep(60)\n')
        popen = ProxyRecorder()
        with self.assertRaisesRegex(busproxy.ProxyError, 'did not become ready in 0.2 seconds'):
            with busproxy.filtered_bus(proxy, 'unix:path=/run/user/1000/bus',
                                       Path(self.tmp.name), {}, popen=popen,
                                       ready_seconds=0.2):
                self.fail('the run must not start')
        self.assertIsNotNone(popen.started[0].returncode)

    def test_a_bus_without_a_socket_path_refuses_the_run(self):
        for address in ('', 'unix:abstract=/tmp/dbus-x', 'tcp:host=localhost,port=1'):
            self.environ['DBUS_SESSION_BUS_ADDRESS'] = address
            with self.assertRaisesRegex(adapters.AdapterError, 'no unix socket path'):
                self.call('codex-reviewed.jsonl')
        self.environ['DBUS_SESSION_BUS_ADDRESS'] = 'unix:guid=1,path=/run/user/7/bus;tcp:x'
        self.assertEqual(codex.bus_socket(self.environ), '/run/user/7/bus')

    def test_refused_until_the_read_reach_check_is_recorded(self):
        with self.assertRaisesRegex(adapters.AdapterError, 'read_reach_checked'):
            self.call('codex-reviewed.jsonl', read_reach_checked='')

    def test_instructions_or_skills_in_the_codex_home_refuse(self):
        for name in ('AGENTS.md', 'AGENTS.override.md', 'skills'):
            path = self.home / name
            path.mkdir() if name == 'skills' else path.write_text('x')
            with self.assertRaisesRegex(adapters.AdapterError, name):
                self.call('codex-reviewed.jsonl')
            path.rmdir() if name == 'skills' else path.unlink()

    def test_model_named_by_an_event(self):
        result, _ = self.call('codex-model-named.jsonl')
        self.assertEqual(result.model_answered, 'gpt-6.2-sol')

    def test_usage_limit_is_a_budget_refusal(self):
        result, _ = self.call('codex-usage-limit.jsonl', returncode=1)
        self.assertIsNone(result.error)
        self.assertIn('usage limit', result.budget_refusal)

    def test_a_failure(self):
        result, _ = self.call('codex-failed.jsonl', returncode=1)
        self.assertIn('stream disconnected', result.error)
        self.assertIsNone(result.budget_refusal)

    def test_a_bad_answer_is_returned_for_validation(self):
        result, _ = self.call('codex-bad-answer.jsonl')
        self.assertIsNone(result.error)
        self.assertTrue(schema.validate_answer(result.answer))

    def test_no_json_events(self):
        run = Recorder(stdout='plain text\n')
        result = codex.call(self.request(provider('codex', key_attributes=KEY_ATTRIBUTES,
                                                  codex_home=str(self.home),
                                                  read_reach_checked='x'), run))
        self.assertIn('no JSON events', result.error)

    def test_plaintext_sign_in_refuses(self):
        (self.home / 'auth.json').write_text('{}')
        with self.assertRaisesRegex(adapters.AdapterError, 'plaintext'):
            self.call('codex-reviewed.jsonl')

    def test_missing_home_refuses(self):
        with self.assertRaisesRegex(adapters.AdapterError, 'does not exist'):
            codex.call(self.request(provider('codex', key_attributes=KEY_ATTRIBUTES,
                                             codex_home=str(self.home / 'none'),
                                             read_reach_checked='x')))
        with self.assertRaisesRegex(adapters.AdapterError, 'codex_home'):
            codex.call(self.request(provider('codex', key_attributes=KEY_ATTRIBUTES)))

    def test_an_api_key_goes_in_the_child_environment_only(self):
        run = Recorder(fixture='codex-reviewed.jsonl', key='sk-other')
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='x')
        codex.call(self.request(prov, run))
        self.assertEqual(run.key_calls[0][0], ['secret-tool', 'lookup', *KEY_ATTRIBUTES])
        argv, kwargs = run.calls[0]
        self.assertEqual(kwargs['env']['CODEX_API_KEY'], 'sk-other')
        self.assertNotIn('sk-other', ' '.join(argv))
        self.assertNotIn('sk-other', kwargs['input'])

    def test_no_key_refuses_the_run(self):
        """The OpenAI terms decision, B: Codex runs only on the project's API key, never on a
        ChatGPT sign-in, so a provider that names no key, or a key missing from the keyring,
        refuses the run before anything starts."""
        run = Recorder(fixture='codex-reviewed.jsonl')
        prov = provider('codex', codex_home=str(self.home), read_reach_checked='x')
        with self.assertRaisesRegex(adapters.AdapterError, 'key_attributes'):
            codex.call(self.request(prov, run))
        run = Recorder(fixture='codex-reviewed.jsonl', key=None)
        prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(self.home),
                        read_reach_checked='x')
        with self.assertRaisesRegex(adapters.AdapterError, 'not in the keyring'):
            codex.call(self.request(prov, run))
        self.assertEqual(run.calls, [])  # codex never ran

    def test_the_policy_names_the_api_key_and_its_prices(self):
        import tomllib
        with (Path(codex.__file__).parents[1] / 'policy.toml').open('rb') as handle:
            installed = tomllib.load(handle)
        for name in ('codex', 'openai-direct'):
            settings = installed['providers'][name]
            self.assertEqual(settings['key_attributes'], KEY_ATTRIBUTES)
            self.assertEqual(settings['prices'], {'input': 2.0, 'cached_input': 0.1,
                                                  'output': 10.0})
        self.assertEqual(installed['providers']['openai-direct']['base_url'],
                         'https://api.openai.com/v1')

    def test_the_documented_fixture_lines_parse(self):
        text = (FIXTURES / 'codex-reviewed.jsonl').read_text()
        final, tokens, model, failures, usage_seen = codex.parse_events(text)
        self.assertEqual(failures, [])
        self.assertTrue(usage_seen)
        self.assertEqual(json.loads(final)['files_not_reviewed'], [])


def chat(answer, model='open-model-1', finish='stop', usage=None):
    return json.dumps({'model': model, 'choices': [{'finish_reason': finish,
                       'message': {'content': json.dumps(answer)}}],
                       'usage': usage or {'prompt_tokens': 100, 'completion_tokens': 10,
                                          'prompt_tokens_details': {'cached_tokens': 20},
                                          'completion_tokens_details':
                                              {'reasoning_tokens': 3}}}).encode()


class Transport:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, url, headers, body, timeout):
        self.calls.append((url, headers, json.loads(body)))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class Http(unittest.TestCase):
    def prov(self, **settings):
        base = {'base_url': 'http://127.0.0.1:8080/v1'}
        base.update(settings)
        return provider('http', model='open-model-1', family='open-weight', **base)

    def test_one_call(self):
        transport = Transport((200, chat(ANSWER)))
        result = http.call(request(self.prov(), transport=transport))
        self.assertEqual(result.answer, ANSWER)
        self.assertEqual(result.model_answered, 'open-model-1')
        self.assertEqual(result.tokens, {'input': 100, 'cached_input': 20,
                                         'cache_write_input': None, 'output': 10,
                                         'reasoning': 3})
        url, headers, body = transport.calls[0]
        self.assertEqual(url, 'http://127.0.0.1:8080/v1/chat/completions')
        self.assertNotIn('Authorization', headers)
        self.assertEqual(body['response_format']['type'], 'json_schema')
        self.assertTrue(body['response_format']['json_schema']['strict'])
        self.assertNotIn('tools', body)
        self.assertEqual(body['messages'][0]['content'], PROMPT.instructions)

    def test_split_with_a_failed_part_is_partial(self):
        parts = [('a.py', prompt.Prompt('i', 'x' * 10)), ('b.py', prompt.Prompt('i', 'y')),
                 ('c.py', prompt.Prompt('i', 'z'))]
        transport = Transport((200, chat(ANSWER)), (500, b'server error'),
                              (200, chat({'findings': 'bad'})))
        req = request(self.prov(max_diff_bytes=5), transport=transport, parts=parts)
        result = http.call(req)
        self.assertIsNone(result.error)
        self.assertEqual(result.chunks_failed, ['b.py', 'c.py'])
        self.assertEqual(len(result.answer['findings']), 1)
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual(result.tokens['input'], 200)

    def test_split_where_every_part_fails(self):
        parts = [('a.py', prompt.Prompt('i', 'x')), ('b.py', prompt.Prompt('i', 'y'))]
        transport = Transport(OSError('refused'), (500, b''))
        result = http.call(request(self.prov(max_diff_bytes=5), transport=transport,
                                   parts=parts))
        self.assertIn('every one of the 2 parts failed', result.error)

    def test_quota_is_a_budget_refusal(self):
        transport = Transport((429, b'{"error": {"code": "insufficient_quota"}}'))
        result = http.call(request(self.prov(), transport=transport))
        self.assertIn('usage limit', result.budget_refusal)
        transport = Transport((429, b'{"error": {"code": "rate_limit_exceeded"}}'))
        self.assertIsNotNone(http.call(request(self.prov(), transport=transport)).error)

    def test_cut_off_answer_fails(self):
        transport = Transport((200, chat(ANSWER, finish='length')))
        self.assertIn('cut off', http.call(request(self.prov(), transport=transport)).error)

    def test_clear_text_to_another_host_is_refused(self):
        for url in ('http://example.com/v1', 'http://10.0.0.5:8080/v1', 'ftp://x/v1', ''):
            with self.assertRaises(adapters.AdapterError, msg=url):
                http.call(request(self.prov(base_url=url), transport=Transport()))
        http.endpoint('http://localhost:8080/v1')
        http.endpoint('https://api.example.com/v1')

    def test_a_key_goes_in_the_header_only(self):
        transport = Transport((200, chat(ANSWER)))
        prov = self.prov(base_url='https://api.example.com/v1',
                         key_attributes=['service', 'rl-cross-review'])
        http.call(request(prov, run=Recorder(), transport=transport))
        url, headers, body = transport.calls[0]
        self.assertEqual(headers['Authorization'], 'Bearer sk-test')
        self.assertNotIn('sk-test', url + json.dumps(body))

    def test_parts_naming_different_models_are_unconfirmed(self):
        parts = [('a.py', prompt.Prompt('i', 'x')), ('b.py', prompt.Prompt('i', 'y'))]
        transport = Transport((200, chat(ANSWER, model='m1')), (200, chat(ANSWER, model='m2')))
        result = http.call(request(self.prov(max_diff_bytes=1), transport=transport,
                                   parts=parts))
        self.assertIsNone(result.model_answered)


class Confinement(unittest.TestCase):
    def test_the_command(self):
        argv = confine.confinement('/work/clone', ['/bin/true'], [('/home/u/bin', '/opt/b')])
        text = ' '.join(argv)
        self.assertEqual(argv[0], 'bwrap')
        self.assertIn('--unshare-all', argv)
        self.assertIn('--tmpfs /home', text)
        self.assertIn(f'--ro-bind {Path("/work/clone").resolve()} /work', text)
        self.assertIn('--ro-bind /home/u/bin /opt/b', text)
        self.assertIn(f'--setenv HOME {confine.SANDBOX_HOME}', text)
        self.assertNotIn('--bind ', text)  # nothing is mounted writable
        self.assertEqual(argv[-2:], ['--', '/bin/true'])

    def test_the_resolver_folder_is_mounted_only_below_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp) / 'plain'
            plain.write_text('nameserver 127.0.0.53\n')
            self.assertEqual(confine.resolver_mounts(plain), [])
            elsewhere = Path(tmp) / 'elsewhere'
            elsewhere.symlink_to(plain)
            self.assertEqual(confine.resolver_mounts(elsewhere), [])
            whole_run = Path(tmp) / 'whole-run'
            whole_run.symlink_to('/run/resolv.conf')
            self.assertEqual(confine.resolver_mounts(whole_run), [])

    def test_no_kiro_adapter_is_built(self):
        with self.assertRaises(KeyError):
            adapters.get('kiro')


def bubblewrap_works():
    if not shutil.which('bwrap'):
        return False
    try:
        probe = subprocess.run(confine.confinement('/', ['/bin/true']), capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=20, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return probe.returncode == 0


REQUIRE_BWRAP = os.environ.get('RL_CROSS_REVIEW_REQUIRE_BWRAP') == '1'


@unittest.skipUnless(REQUIRE_BWRAP or bubblewrap_works(),
                     'bubblewrap cannot start user namespaces here (set '
                     'RL_CROSS_REVIEW_REQUIRE_BWRAP=1 to fail instead)')
class RealConfinement(unittest.TestCase):
    """Decision 11, A: inside the confinement a read of a file outside the clone fails. On the
    workstation it needs the AppArmor profile bwrap-userns-restrict; with
    RL_CROSS_REVIEW_REQUIRE_BWRAP=1 it runs, and fails, wherever bubblewrap cannot start."""

    def run_inside(self, clone, inner):
        return subprocess.run(confine.confinement(clone, inner), capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=30, check=False,
                              env={'PATH': '/usr/bin:/bin'})

    def test_only_the_clone_is_readable(self):
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / 'clone'
            clone.mkdir()
            (clone / 'inside.txt').write_text('inside\n')
            inside = self.run_inside(clone, ['/bin/cat', 'inside.txt'])
            self.assertEqual(inside.returncode, 0, inside.stderr)
            self.assertEqual(inside.stdout, 'inside\n')
            outside = self.run_inside(clone, ['/bin/cat', str(Path(__file__).resolve())])
            self.assertNotEqual(outside.returncode, 0)
            self.assertEqual(outside.stdout, '')
            home = self.run_inside(clone, ['/bin/ls', '-A', confine.SANDBOX_HOME])
            self.assertEqual(home.stdout, '')
            write = self.run_inside(clone, ['/bin/sh', '-c', 'echo x > inside.txt'])
            self.assertNotEqual(write.returncode, 0)
            self.assertEqual((clone / 'inside.txt').read_text(), 'inside\n')


@unittest.skipUnless(REQUIRE_BWRAP or bubblewrap_works(),
                     'bubblewrap cannot start user namespaces here (set '
                     'RL_CROSS_REVIEW_REQUIRE_BWRAP=1 to fail instead)')
class RealCodexConfinement(unittest.TestCase):
    """Decision 13, A: the codex adapter's own bubblewrap command, run for real with a stand-in
    for the Codex binary. Inside, a read of a file outside the empty folder fails, the home is
    empty, the Codex home is readable but not writable, and the bus socket is there. The spec's
    read-reach check is this test passing on the workstation with RL_CROSS_REVIEW_REQUIRE_BWRAP=1."""

    def test_only_the_empty_folder_and_the_mounts_are_readable(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            outside = tmp / 'outside.txt'
            outside.write_text('outside\n')
            home = tmp / 'codex-home'
            home.mkdir()
            (home / 'config.toml').write_text('x = 1\n')
            filtered = tmp / 'filtered-bus'
            listener = socket.socket(socket.AF_UNIX)
            self.addCleanup(listener.close)
            listener.bind(str(filtered))
            bus = tmp / 'session-bus'  # the real socket's path, which the filter's replaces
            environ = fake_programs(tmp / 'bin', ENVIRON, names=('codex',), proxy=False)
            codex_installed_at(self, tmp / 'bin' / 'codex')
            environ.update(PATH=f'{environ["PATH"]}:/usr/bin:/bin',
                           DBUS_SESSION_BUS_ADDRESS=f'unix:path={bus}')
            (tmp / 'bin' / 'codex').write_text('\n'.join([
                '#!/bin/sh',
                f"cat '{outside}' && echo READ-OUTSIDE",
                f"cat '{Path(__file__).resolve()}' >/dev/null 2>&1 && echo READ-TESTS",
                'printf "home: %s\\n" "$(ls -A "$HOME")"',
                'printf "work: %s\\n" "$(ls -A /work)"',
                'cat "$CODEX_HOME/config.toml"',
                'touch "$CODEX_HOME/new" 2>/dev/null && echo WROTE-HOME',
                f"test -S '{bus}' && echo BUS", '']))
            workdir = tmp / 'work'
            workdir.mkdir()
            prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(home))
            argv = codex.confined(request(prov, environ=environ), workdir, home.resolve(),
                                  environ, filtered)
            env = adapters.child_env(environ, {'CODEX_HOME': str(home.resolve()),
                                               'HOME': confine.SANDBOX_HOME})
            result = subprocess.run(argv, capture_output=True, text=True, env=env,
                                    stdin=subprocess.DEVNULL, timeout=30, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = result.stdout.splitlines()
            self.assertNotIn('READ-OUTSIDE', lines)
            self.assertNotIn('READ-TESTS', lines)
            self.assertNotIn('WROTE-HOME', lines)
            self.assertIn('home: ', lines)
            self.assertIn('work: ', lines)
            self.assertIn('x = 1', lines)
            self.assertIn('BUS', lines)
            self.assertFalse((home / 'new').exists())


SESSION_BUS = os.environ.get('DBUS_SESSION_BUS_ADDRESS', '')


def filter_can_run():
    """The real proxy, a session bus with a socket path, and dbus-send are all here."""
    try:
        codex.bus_socket(os.environ)
    except adapters.AdapterError:
        return False
    return bool(shutil.which('xdg-dbus-proxy') and shutil.which('dbus-send'))


def dbus_send(address, destination, path, method, *args, runner=subprocess.run, prefix=()):
    return runner([*prefix, 'dbus-send', f'--bus={address}', '--print-reply',
                   f'--dest={destination}', path, method, *args], capture_output=True,
                  text=True, stdin=subprocess.DEVNULL, timeout=20, check=False,
                  env={'PATH': '/usr/bin:/bin'})


@unittest.skipUnless(filter_can_run(), 'xdg-dbus-proxy, dbus-send or a session bus with a '
                     'socket path is not available here')
class RealBusFilter(unittest.TestCase):
    """Decision 19, A: through the real xdg-dbus-proxy on the real session bus, the bus itself
    answers, and the user's systemd manager is neither listed nor reachable."""

    def test_systemd_is_not_reachable_through_the_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            with busproxy.filtered_bus(shutil.which('xdg-dbus-proxy'), SESSION_BUS, tmp,
                                       {'PATH': '/usr/bin:/bin'}) as bus:
                address = f'unix:path={bus}'
                names = dbus_send(address, 'org.freedesktop.DBus', '/org/freedesktop/DBus',
                                  'org.freedesktop.DBus.ListNames')
                self.assertEqual(names.returncode, 0, names.stderr)
                self.assertNotIn('org.freedesktop.systemd1', names.stdout)
                systemd = dbus_send(address, 'org.freedesktop.systemd1',
                                    '/org/freedesktop/systemd1',
                                    'org.freedesktop.DBus.Peer.Ping')
                self.assertNotEqual(systemd.returncode, 0)
            # the unfiltered bus does reach it, so the refusal above is the filter's
            direct = dbus_send(SESSION_BUS, 'org.freedesktop.systemd1',
                               '/org/freedesktop/systemd1', 'org.freedesktop.DBus.Peer.Ping')
            if direct.returncode != 0:
                self.skipTest('the session bus has no user systemd manager to compare with')


@unittest.skipUnless(filter_can_run() and (REQUIRE_BWRAP or bubblewrap_works()),
                     'xdg-dbus-proxy, dbus-send, a session bus or bubblewrap is not available '
                     'here')
class RealFilteredConfinement(unittest.TestCase):
    """Decision 19, A: inside the codex adapter's own confinement, with the filter's socket
    mounted where the session bus's socket is, the user's systemd manager is not reachable."""

    def test_systemd_is_not_reachable_from_inside(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            home = tmp / 'codex-home'
            home.mkdir()
            environ = fake_programs(tmp / 'bin', ENVIRON, names=('codex',), proxy=False)
            codex_installed_at(self, tmp / 'bin' / 'codex')
            environ.update(PATH=f'{environ["PATH"]}:/usr/bin:/bin',
                           DBUS_SESSION_BUS_ADDRESS=SESSION_BUS)
            workdir = tmp / 'work'
            workdir.mkdir()
            (tmp / 'bus').mkdir()
            prov = provider('codex', key_attributes=KEY_ATTRIBUTES, codex_home=str(home))
            with busproxy.filtered_bus(shutil.which('xdg-dbus-proxy'), SESSION_BUS,
                                       tmp / 'bus', {'PATH': '/usr/bin:/bin'}) as bus:
                argv = codex.confined(request(prov, environ=environ), workdir,
                                      home.resolve(), environ, bus)
                outer = argv[:argv.index('--') + 1]
                names = dbus_send(SESSION_BUS, 'org.freedesktop.DBus',
                                  '/org/freedesktop/DBus', 'org.freedesktop.DBus.ListNames',
                                  prefix=outer)
                self.assertEqual(names.returncode, 0, names.stderr)
                self.assertNotIn('org.freedesktop.systemd1', names.stdout)
                systemd = dbus_send(SESSION_BUS, 'org.freedesktop.systemd1',
                                    '/org/freedesktop/systemd1',
                                    'org.freedesktop.DBus.Peer.Ping', prefix=outer)
                self.assertNotEqual(systemd.returncode, 0)


if __name__ == '__main__':
    unittest.main()
