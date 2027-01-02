# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-cross-review: review a change with the policy's provider and print one findings document.

Usage:
  rl-cross-review --base <ref> --head <ref> [--pr <number>] [--class <class>] [--clone <dir>]
  rl-cross-review --diff <file> [--pr <number>] [--class <class>] [--clone <dir>]
  rl-cross-review --check-policy --docs-clone <dir>

  --base, --head  the change is `git diff <base>...<head>` in the clone, whose working tree must
                  be clean. The merge gate's paths list is read at origin/main, never at --base
                  or the head's merge base.
  --diff FILE     a unified diff instead; the document's `head` is the file's SHA-256, its
                  `base` the commit of origin/main, where the paths list is read from.
  --pr NUMBER     adds the pull request's body to the prompt as untrusted text, read with
                  `rl-agent-gh pr view`, and lets a filled Change section class it production.
  --class CLASS   raises the class (`production`, `code`, `spec`, `procedure` or `docs`); a
                  value that would lower it is refused.
  --clone DIR     the clone (default: the current folder). Its `origin` must be on the policy's
                  repository list (decision 4, answered A).
  --check-policy  compares the installed policy with `main` of the `russetleaf-docs` clone
                  --docs-clone names, and prints the `Pace:` segment when they differ.

The policy and the prompts are read only from the installed copy in ~/.local/lib/rl-cross-review/
(decision 12, answered B); there is no option to read them from elsewhere. The document is
written to ~/.local/state/russetleaf/verify/<run_id>.json and printed on standard output
(decision 9, answered A: local only).

Exit 0: a document printed whose outcome is reviewed, unconfirmed-model, partial or skipped.
Exit 1: a document printed whose outcome is failed (the change is reviewed by hand), or, with
--check-policy, a policy that differs from `main`. Exit 2: the run is refused before any
provider is called (a clone off the list, a dirty tree, a secret in the diff, a class lowered, a
policy or prompt that cannot be read, a provider that has not passed the evaluation).
"""
import argparse
import importlib
import json
import subprocess
import sys

from . import changes, engine, policy, prompt

GH_TIMEOUT_SECONDS = 60


def read_pr_body(clone, number):
    """Return a pull request's body through `rl-agent-gh pr view`, the agents' way to GitHub."""
    try:
        result = subprocess.run(['rl-agent-gh', 'pr', 'view', str(number), '--json', 'body',
                                 '--jq', '.body'], capture_output=True, text=True, cwd=clone,
                                stdin=subprocess.DEVNULL, timeout=GH_TIMEOUT_SECONDS,
                                check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise engine.RunError(f'the pull request body could not be read ({error})') from None
    if result.returncode != 0:
        raise engine.RunError(f'rl-agent-gh pr view {number} failed')
    return result.stdout


def default_ledger():
    """Return the ledger module when it is installed (another part of the build), else None."""
    try:
        return importlib.import_module(f'{__package__}.ledger')
    except ImportError:
        return None


def parser():
    result = argparse.ArgumentParser(prog='rl-cross-review', description=__doc__.splitlines()[0])
    result.add_argument('--base')
    result.add_argument('--head')
    result.add_argument('--diff')
    result.add_argument('--pr', type=int)
    result.add_argument('--class', dest='caller_class')
    result.add_argument('--clone', default='.')
    result.add_argument('--check-policy', action='store_true')
    result.add_argument('--docs-clone')
    return result


def main(argv=None, policy_path=policy.INSTALLED_POLICY, prompts_dir=prompt.INSTALLED_PROMPTS,
         output_dir=engine.OUTPUT_DIR, ledger=..., pr_body=read_pr_body,
         scan=changes.scan_secrets, run_command=None, transport=None, environ=None):
    """The command. The keyword arguments exist for the tests only; the command line cannot set
    them, so the policy and the prompts always come from the installed copy."""
    args = parser().parse_args(argv)
    if args.check_policy:
        if not args.docs_clone:
            print('rl-cross-review: --check-policy needs --docs-clone', file=sys.stderr)
            return 2
        matches, segment = policy.check_installed(args.docs_clone, policy_path)
        print(segment or 'verify policy matches main')
        return 0 if matches else 1
    try:
        if args.diff and (args.head or args.base):
            raise engine.RunError('give --diff, or --base and --head, not both')
        if not args.diff and not (args.base and args.head):
            raise engine.RunError('give --base and --head, or --diff')
        pol = policy.load(policy_path)
        owner, name = policy.repository(args.clone)
        policy.require_allowed(pol, owner, name)
        body = pr_body(args.clone, args.pr) if args.pr is not None else None
        if args.diff:
            diff, paths, digest = changes.from_file(args.diff)
            base = changes.git(args.clone, 'rev-parse', '--verify',
                               f'{engine.MAIN}^{{commit}}').strip()
            change = engine.Change(diff, paths, base, f'sha256:{digest}', body)
        else:
            diff, paths, base, head = changes.from_refs(args.clone, args.base, args.head)
            change = engine.Change(diff, paths, base, head, body)
        document, _ = engine.run(
            args.clone, change, pol, f'{owner}/{name}', args.caller_class, prompts_dir,
            output_dir, default_ledger() if ledger is ... else ledger, scan, run_command,
            transport, environ)
    except (engine.RunError, changes.ChangeError, policy.PolicyError) as error:
        print(f'rl-cross-review: refused: {error}', file=sys.stderr)
        return 2
    print(json.dumps(document, indent=2))
    return 1 if document['outcome'] == 'failed' else 0
