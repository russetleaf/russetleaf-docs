#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for rl_cross_review/policy.py. Policies are read from temporary folders, never the home."""
import tempfile
import unittest
from pathlib import Path

from rl_cross_review_helpers import TOOLS, git, make_repo, write_policy
from rl_cross_review import classify, cli, policy

SOURCE = TOOLS / 'rl_cross_review' / 'policy.toml'


def change(production, kind):
    return classify.ChangeClass(production, kind, 'none', ())


class Load(unittest.TestCase):
    def test_the_default_path_is_the_installed_copy(self):
        self.assertEqual(policy.INSTALLED_POLICY,
                         Path.home() / '.local' / 'lib' / 'rl-cross-review' / 'policy.toml')
        self.assertEqual(policy.load.__defaults__[0], policy.INSTALLED_POLICY)

    def test_the_command_line_cannot_name_another_policy(self):
        options = {option for action in cli.parser()._actions for option in action.option_strings}
        self.assertFalse({option for option in options if 'policy' in option}
                         - {'--check-policy'})
        self.assertNotIn('--prompts', options)

    def test_the_source_policy(self):
        pol = policy.load(SOURCE)
        self.assertEqual(pol.tier, 'standard')  # decision 7, answered A
        self.assertEqual(pol.repositories, ('russetleaf-docs', 'russetleaf-gitops',
                                            'russetleaf-infra', 'russetleaf-wordpress'))
        self.assertEqual((pol.provider.name, pol.provider.adapter), ('codex', 'codex'))
        self.assertEqual([item.model_family for item in pol.fallback], ['open-weight'])
        self.assertFalse(pol.provider.usable)  # no evaluation record yet

    def test_missing_policy(self):
        with self.assertRaisesRegex(policy.PolicyError, 'setup-ubuntu.sh'):
            policy.load('/nonexistent/policy.toml')

    def test_inconsistent_policies_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = write_policy(tmp).read_text()
            cases = {
                'tier = "huge"': good.replace('tier = "standard"', 'tier = "huge"'),
                'anthropic main': good.replace('provider = "codex"', 'provider = "claude"'),
                'claude before local': good.replace('fallback = ["local"]',
                                                    'fallback = ["claude", "local"]'),
                'unknown fallback': good.replace('fallback = ["local"]', 'fallback = ["x"]'),
                'main in fallback': good.replace('fallback = ["local"]', 'fallback = ["codex"]'),
                'bad adapter': good.replace('adapter = "codex"', 'adapter = "pr-agent"'),
                'not toml': 'tier = ',
            }
            for name, text in cases.items():
                path = Path(tmp) / 'bad.toml'
                path.write_text(text)
                with self.assertRaises(policy.PolicyError, msg=name):
                    policy.load(path)

    def test_local_then_claude_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            pol = policy.load(write_policy(tmp, fallback='["local", "claude"]'))
            self.assertEqual([item.name for item in pol.fallback], ['local', 'claude'])

    def test_a_provider_without_model_or_evaluation_is_not_usable(self):
        with tempfile.TemporaryDirectory() as tmp:
            pol = policy.load(write_policy(tmp, evaluation='', local_model=''))
            self.assertFalse(pol.provider.usable)
            self.assertIn('no evaluation', pol.provider.unusable_reason())
            self.assertIn('no model and no evaluation', policy.Provider(
                'x', 'http', 'v', '', 'f', '', {}).unusable_reason())


class Decide(unittest.TestCase):
    def test_the_tier_table(self):
        table = {
            'small': {'production': True, 'code': False, 'spec': False, 'procedure': False,
                      'docs': False},
            'standard': {'production': True, 'code': True, 'spec': True, 'procedure': True,
                         'docs': False},
            'full': {'production': True, 'code': True, 'spec': True, 'procedure': True,
                     'docs': True},
        }
        for tier, row in table.items():
            for name, expected in row.items():
                if name == 'production':
                    for kind in classify.KINDS:
                        self.assertTrue(policy.decide(change(True, kind), tier)[0])
                else:
                    runs, rule = policy.decide(change(False, name), tier)
                    self.assertEqual(runs, expected, (tier, name))
                    self.assertIn(f'tier {tier}', rule)


class Repository(unittest.TestCase):
    def test_remote_forms(self):
        for url, expected in (('git@github.com:russetleaf/russetleaf-docs.git',
                               ('russetleaf', 'russetleaf-docs')),
                              ('ssh://git@github.com/russetleaf/russetleaf-infra',
                               ('russetleaf', 'russetleaf-infra'))):
            match = policy.REMOTE.match(url)
            self.assertEqual((match['owner'], match['name']), expected)
        self.assertIsNone(policy.REMOTE.match('https://github.com/russetleaf/russetleaf-docs'))

    def test_the_list_refuses_private_and_other_repositories(self):
        pol = policy.load(SOURCE)
        policy.require_allowed(pol, 'russetleaf', 'russetleaf-gitops')
        for owner, name in (('russetleaf', 'russetleaf-llm-summarizer'),
                            ('russetleaf', 'russetleaf-agent-state'),
                            ('russetleaf', 'russetleaf-onprem-jobs'),
                            ('someone', 'russetleaf-docs')):
            with self.assertRaises(policy.PolicyError):
                policy.require_allowed(pol, owner, name)

    def test_repository_of_a_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, _, _ = make_repo(tmp, {'a': 'a'}, {'b': 'b'},
                                   origin='git@github.com:russetleaf/russetleaf-wordpress.git')
            self.assertEqual(policy.repository(repo), ('russetleaf', 'russetleaf-wordpress'))


class CheckInstalled(unittest.TestCase):
    def test_match_and_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = SOURCE.read_text()
            repo, _, head = make_repo(tmp, {}, {policy.SOURCE_PATH: text})
            git(repo, 'update-ref', 'refs/remotes/origin/main', head)
            installed = Path(tmp) / 'installed.toml'
            installed.write_text(text)
            self.assertEqual(policy.check_installed(repo, installed), (True, None))
            installed.write_text(text.replace('standard', 'full'))
            self.assertEqual(policy.check_installed(repo, installed),
                             (False, 'verify policy differs from main'))
            self.assertEqual(policy.check_installed(repo, Path(tmp) / 'none')[1],
                             'verify policy not installed')
            self.assertIn('unchecked', policy.check_installed(tmp, installed)[1])


if __name__ == '__main__':
    unittest.main()
