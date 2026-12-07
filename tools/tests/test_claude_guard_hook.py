# This program is licensed under the terms of the GNU General Public License v3.0.
"""Tests for tools/claude_guard_hook.py: what it refuses, and what it leaves alone."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import claude_guard_hook  # noqa: E402

HOOK = Path(__file__).resolve().parents[1] / 'claude_guard_hook.py'

REFUSED = [
    "git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q https://github.com/russetleaf/russetleaf-docs.git main",
    "git -c credential.helper= -c credential.helper='!gh auth git-credential' pull -q --ff-only https://github.com/smscully/private-claude-notes.git main",
    'git push https://github.com/russetleaf/russetleaf-infra.git branch',
    'git clone https://gitlab.com/russetleaf/russetleaf-docs.git',
    'git remote set-url origin https://github.com/russetleaf/russetleaf-docs.git',
    'git config --global credential.helper store',
    "git -c url.https://github.com/.insteadOf=git@github.com: fetch",
    'gh auth token',
    'export GH_TOKEN="$(gh auth token)"',
    'cat ~/.aws/cli/cache/abc.json',
    'for f in $(find ~/.aws/cli -type f); do head "$f"; done; ls ~/.aws/sso/cache',
    'jq . ~/.aws/credentials',
    'cat ~/.config/gh/hosts.yml',
]

ALLOWED = [
    'git push -u origin my-branch',
    'git pull --ff-only',
    'git fetch origin',
    'gh pr create --title t --body-file f',
    'gh pr merge 12 --squash --delete-branch',
    'gh auth status',
    'curl -s https://api.github.com/repos/opentofu/opentofu/releases',
    'aws sts get-caller-identity --profile rl-mgmt-admin',
    'ls -la ~/.aws/cli',
    'cat ~/.aws/config',
    "jq 'keys' ~/.aws/cli/agent-toolkit/state.json",
]


class CheckTest(unittest.TestCase):
    def test_refused(self):
        for command in REFUSED:
            with self.subTest(command=command):
                self.assertIsNotNone(claude_guard_hook.check(command))

    def test_allowed(self):
        for command in ALLOWED:
            with self.subTest(command=command):
                self.assertIsNone(claude_guard_hook.check(command))


class HookTest(unittest.TestCase):
    def run_hook(self, event):
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event),
                              capture_output=True, text=True, check=True)

    def test_a_refused_command_gets_a_deny_decision_with_the_reason(self):
        result = self.run_hook({'tool_name': 'Bash', 'tool_input': {'command': 'gh auth token'}})
        output = json.loads(result.stdout)['hookSpecificOutput']
        self.assertEqual(output['hookEventName'], 'PreToolUse')
        self.assertEqual(output['permissionDecision'], 'deny')
        self.assertIn('ask the operator', output['permissionDecisionReason'])

    def test_an_allowed_command_gets_no_output(self):
        result = self.run_hook({'tool_name': 'Bash', 'tool_input': {'command': 'git push'}})
        self.assertEqual(result.stdout, '')

    def test_other_tools_and_bad_input_are_left_alone(self):
        self.assertEqual(self.run_hook({'tool_name': 'Read', 'tool_input': {'file_path': '/x'}}).stdout, '')
        result = subprocess.run([sys.executable, str(HOOK)], input='not json',
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()
