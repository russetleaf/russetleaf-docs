#!/usr/bin/env python3
# This program is licensed under the terms of the GNU General Public License v3.0.
"""Check which GitHub Actions triggers may reach the self-hosted runners (Phase 1 step 5.5).

The self-hosted runners serve only the private repository russetleaf-onprem-jobs, and
the public repositories start its jobs through the dispatch App, whose key is in each
public repository's `dispatch` environment (step 5.5 spec, decision 3A). This check
enforces the trigger rules on a repository's workflow files:

In a public repository (the default):
  - no job runs on a self-hosted runner (the label `self-hosted`, a label starting with
    `rl-onprem`, compared without regard to case, since GitHub's labels are
    case-insensitive, or a runner group);
  - a workflow with a job in the `dispatch` environment is triggered only by
    `workflow_dispatch`, `schedule`, or `push` to `main` alone (never by
    `pull_request_target` or `workflow_run`, which run with the default branch as
    GITHUB_REF and so pass the environment's branch rule with a fork's influence, nor by
    `pull_request` or `workflow_call`), and never checks out another ref.

In the private repository (`--private`):
  - no workflow is triggered by `pull_request_target` or `workflow_run`;
  - a workflow with a job on a self-hosted runner is triggered only by
    `workflow_dispatch`, `schedule`, or `push` to `main` alone, and each such job's `if`
    is exactly `github.ref == 'refs/heads/main'` (nothing more, so `|| true` cannot
    weaken it). The rule is applied to the self-hosted jobs only, so the repository's
    own checks can still run on `pull_request`; that reading of decision 3A is pending
    the operator's answer (step 5.5 spec), and the check keeps it until then.

In both:
  - a job's `runs-on` and `environment` are written out, never expressions (`${{ }}`),
    which this check could not read, so a matrix or an expression cannot route a job to
    a self-hosted runner or the dispatch environment unseen;
  - no `run:` step, and no `actions/github-script` `script:`, expands `inputs.*` or
    `github.event.inputs.*` directly; inputs reach a script through `env:`.

Usage: tools/check_workflow_triggers.py [--private] [DIR]  (DIR defaults to
.github/workflows). Exits 1 and prints one line per problem when a rule is broken.
"""
import argparse
import re
import sys
from pathlib import Path

import yaml

ALLOWED_TRIGGERS = {'workflow_dispatch', 'schedule', 'push'}
FORBIDDEN_IN_PRIVATE = {'pull_request_target', 'workflow_run'}
DISPATCH_ENVIRONMENT = 'dispatch'
MAIN_GUARD = re.compile(r"\s*(?:\$\{\{\s*)?github\.ref\s*==\s*'refs/heads/main'\s*(?:\}\}\s*)?")
EXPRESSION = '${{'
INPUT_EXPANSION = re.compile(r'\$\{\{[^}]*\b(?:github\.event\.)?inputs\.')


def triggers(workflow):
    """The workflow's triggers as a dict of event name to its filter (or None).

    PyYAML reads the key `on` as the boolean True, so both are looked up.
    """
    on = workflow.get('on', workflow.get(True))
    if on is None:
        return {}
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {event: None for event in on}
    return dict(on)


def runner_labels(job):
    """The labels a job's runs-on names, and whether it names a runner group."""
    runs_on = job.get('runs-on')
    if runs_on is None:
        return [], False
    if isinstance(runs_on, str):
        return [runs_on], False
    if isinstance(runs_on, list):
        return [str(label) for label in runs_on], False
    labels = runs_on.get('labels', [])
    if isinstance(labels, str):
        labels = [labels]
    return [str(label) for label in labels], 'group' in runs_on


def self_hosted(job):
    """Whether a job asks for a self-hosted runner."""
    labels, group = runner_labels(job)
    return group or any(label.lower() == 'self-hosted' or label.lower().startswith('rl-onprem') for label in labels)


def expression_valued(job):
    """Which of a job's runs-on and environment are written as expressions."""
    found = []
    if EXPRESSION in str(job.get('runs-on', '')):
        found.append('runs-on')
    if EXPRESSION in str(environment(job) or ''):
        found.append('environment')
    return found


def script_text(step):
    """The script a step runs: its run:, or actions/github-script's script:."""
    text = str(step.get('run', ''))
    if str(step.get('uses', '')).startswith('actions/github-script@'):
        text += str((step.get('with') or {}).get('script', ''))
    return text


def environment(job):
    """The name of a job's environment, or None."""
    env = job.get('environment')
    if isinstance(env, dict):
        return env.get('name')
    return env


def trigger_problems(events):
    """Why a workflow's triggers are not limited to workflow_dispatch, schedule and push to main."""
    problems = []
    for event, spec in events.items():
        if event not in ALLOWED_TRIGGERS:
            problems.append(f'triggered by {event}')
        elif event == 'push':
            spec = spec or {}
            if spec.get('branches') != ['main'] or set(spec) - {'branches', 'paths', 'paths-ignore'}:
                problems.append('push not limited to the branch main alone')
    return problems


def checks_out_another_ref(workflow):
    """Whether any step of the workflow uses actions/checkout with a ref."""
    for job in (workflow.get('jobs') or {}).values():
        for step in job.get('steps') or []:
            uses = str(step.get('uses', ''))
            if uses.startswith('actions/checkout@') and 'ref' in (step.get('with') or {}):
                return True
    return False


def check_workflow(path, workflow, private):
    """The problems in one workflow file, each as a line naming the file and the job."""
    problems = []
    events = triggers(workflow)
    jobs = workflow.get('jobs') or {}
    if private:
        for event in sorted(FORBIDDEN_IN_PRIVATE & set(events)):
            problems.append(f'{path}: triggered by {event}, which the private repository never uses')
    for name, job in jobs.items():
        job = job or {}
        where = f'{path}: job {name}'
        if self_hosted(job):
            if not private:
                problems.append(f'{where}: runs on a self-hosted runner in a public repository')
            else:
                problems += [f'{where}: on a self-hosted runner but {p}' for p in trigger_problems(events)]
                if not MAIN_GUARD.fullmatch(str(job.get('if', ''))):
                    problems.append(f"{where}: on a self-hosted runner without exactly if: github.ref == 'refs/heads/main'")
        for key in expression_valued(job):
            problems.append(f'{where}: {key} is an expression; write it out so the check can read it')
        if environment(job) == DISPATCH_ENVIRONMENT and not private:
            problems += [f'{where}: uses the dispatch environment but {p}' for p in trigger_problems(events)]
            if checks_out_another_ref(workflow):
                problems.append(f'{where}: uses the dispatch environment in a workflow that checks out another ref')
        for step in job.get('steps') or []:
            if INPUT_EXPANSION.search(script_text(step)):
                problems.append(f'{where}: a step\'s script expands inputs directly; pass them through env:')
    return problems


def check(directory, private):
    """The problems in every workflow file of a directory."""
    problems = []
    for path in sorted([*directory.glob('*.yml'), *directory.glob('*.yaml')]):
        workflow = yaml.safe_load(path.read_text()) or {}
        problems += check_workflow(path, workflow, private)
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--private', action='store_true', help='apply the private repository rules')
    parser.add_argument('directory', nargs='?', default='.github/workflows', type=Path)
    args = parser.parse_args(argv)
    if not args.directory.is_dir():
        print(f'{args.directory}: no such directory')
        return 1
    problems = check(args.directory, args.private)
    for problem in problems:
        print(problem)
    print(f'{len(problems)} problem(s)')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
