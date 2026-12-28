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
    'cat ~/.kube/config',
    'yq . ~/.talos/config',
    'jq . "$HOME/.config/Bitwarden CLI/data.json"',
    'cat .env',
    'source ./.env',
    'grep TOKEN infra/.env',
    # The credential folder is still matched wherever a command would open it:
    'cat "$HOME/.config/Bitwarden CLI RussetLeaf/data.json"',
    'grep -r token \'/home/operator/.config/Bitwarden CLI RussetLeaf\'',
    "sed -n p ~/.kube/config",
    "cat <<'EOF' > ~/.kube/config\nx\nEOF",
    'git commit -m "$(cat ~/.kube/config)"',
    "python3 - <<'EOF'\nopen('/home/operator/.kube/config').read()\nEOF",
    'cat <<EOF\n$(cat ~/.kube/config)\nEOF',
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
    'kubectl get nodes',
    'talosctl -n 10.10.0.11 version',
    'direnv exec envs/onprem sh -c true',
    'cat envs/onprem/.envrc',
    'cp .env.example .env.sample',
    'bw status',
    # Text that only names the credential folder, as words (decision log, 2026-12-28):
    "git commit -S -m 'Guides: each block sets the Bitwarden CLI data folder itself'",
    'git commit -S -m "Runbook: the Bitwarden CLI RussetLeaf folder is set in every block"',
    "git commit -S -F - <<'EOF'\nRunbook: Bitwarden CLI RussetLeaf set per block\nEOF",
    "gh pr create --title 'Unlock: Bitwarden CLI folder' --body-file f",
    "sed -i 's|Bitwarden CLI|Bitwarden CLI RussetLeaf|' docs/runbooks/credential-leak.md",
    "grep -rn 'Bitwarden CLI' docs/",
    "cat <<'EOF' > docs/notes.md\nexport BITWARDENCLI_APPDATA_DIR=\"${HOME}/.config/Bitwarden CLI RussetLeaf\"\nEOF",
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

    def test_an_allowed_file_and_another_tool_get_no_output(self):
        self.assertEqual(self.run_hook({'tool_name': 'Read', 'tool_input': {'file_path': '/x'}}).stdout, '')
        self.assertEqual(self.run_hook({'tool_name': 'WebFetch', 'tool_input': {'url': 'https://x'}}).stdout, '')

    def test_a_credential_file_gets_a_deny_decision(self):
        result = self.run_hook({'tool_name': 'Read', 'tool_input': {'file_path': '~/.talos/config'}})
        self.assertEqual(json.loads(result.stdout)['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_bad_input_is_refused(self):
        for text in ('not json', '[]', '{"tool_name": "Bash", "tool_input": "x"}'):
            with self.subTest(text=text):
                result = subprocess.run([sys.executable, str(HOOK)], input=text,
                                        capture_output=True, text=True, check=True)
                output = json.loads(result.stdout)['hookSpecificOutput']
                self.assertEqual(output['permissionDecision'], 'deny')


HOME = '/home/operator'

FILE_REFUSED = [
    ('Read', {'file_path': f'{HOME}/.aws/cli/cache/abc.json'}),
    ('Read', {'file_path': f'{HOME}/.aws/sso/cache/abc.json'}),
    ('Read', {'file_path': f'{HOME}/.aws/credentials'}),
    ('Read', {'file_path': f'{HOME}/.kube/config'}),
    ('Read', {'file_path': f'{HOME}/.talos/config'}),
    ('Read', {'file_path': f'{HOME}/.config/gh/hosts.yml'}),
    ('Read', {'file_path': f'{HOME}/.config/Bitwarden CLI/data.json'}),
    ('Read', {'file_path': '/srv/app/.env'}),
    ('Edit', {'file_path': f'{HOME}/.kube/config', 'old_string': 'a', 'new_string': 'b'}),
    ('Write', {'file_path': f'{HOME}/.talos/config', 'content': 'x'}),
    ('NotebookEdit', {'notebook_path': f'{HOME}/.talos/notes.ipynb'}),
    ('Grep', {'pattern': 'token', 'path': f'{HOME}/.aws/sso/cache'}),
    ('Grep', {'pattern': 'token', 'path': f'{HOME}', 'glob': '.env'}),
    ('Glob', {'pattern': '**/.kube/*', 'path': f'{HOME}'}),
    ('Glob', {'pattern': '*', 'path': f'{HOME}/.talos'}),
]

FILE_ALLOWED = [
    ('Read', {'file_path': f'{HOME}/.aws/config'}),
    ('Read', {'file_path': f'{HOME}/GitHub/russetleaf-docs/AGENTS.md'}),
    ('Read', {'file_path': f'{HOME}/GitHub/russetleaf-infra/envs/onprem/.envrc'}),
    ('Read', {'file_path': f'{HOME}/GitHub/russetleaf-docs/.env.example'}),
    ('Read', {'file_path': f'{HOME}/.kubectl-notes.md'}),
    ('Edit', {'file_path': f'{HOME}/GitHub/russetleaf-docs/README.md'}),
    ('Grep', {'pattern': 'kubeconfig', 'path': f'{HOME}/GitHub/russetleaf-docs'}),
    ('Glob', {'pattern': '**/*.md', 'path': f'{HOME}/GitHub/russetleaf-docs'}),
]


class FileToolTest(unittest.TestCase):
    def test_refused(self):
        for tool, tool_input in FILE_REFUSED:
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertIsNotNone(claude_guard_hook.check_file_tool(tool_input, HOME))

    def test_allowed(self):
        for tool, tool_input in FILE_ALLOWED:
            with self.subTest(tool=tool, tool_input=tool_input):
                self.assertIsNone(claude_guard_hook.check_file_tool(tool_input, HOME))

    def test_a_relative_path_is_resolved_before_the_check(self):
        self.assertTrue(claude_guard_hook.protected_path(f'{HOME}/GitHub/../.kube/config', HOME))


if __name__ == '__main__':
    unittest.main()
