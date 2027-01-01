# This program is licensed under the terms of the GNU General Public License v3.0.
"""One run of `rl-verify`: from the change to the validated findings document.

The steps (the spec's "The shape"): check the clone against the policy's repository list; read
the change; classify it, with the merge gate's paths list read from `origin/main` (for a
`--base`/`--head` change, from the merge base of the head with `origin/main`), never from the
caller's `--base`, so a caller cannot choose an older list; decide from the tier whether it
runs; scan the diff and the pull request body for secrets; build the prompt; call the main
provider's adapter, then the fallback order when it fails; validate the answer; write the document; hand its ledger record to the ledger.

The outcomes:
  - `skipped-by-policy`: the tier skips the class; `skip_reason` is the rule that matched;
  - `skipped-by-budget`: the provider refused the run for a usage limit; no fallback is tried,
    since a pause of the plan is not a failure (the spec, "A fallback run is marked");
  - `failed`: every provider in the order failed, or the answer failed the schema (an answer
    that fails validation is never a run with no findings);
  - `unconfirmed-model`: the answer is valid but the provider's output did not name the pinned
    model; the findings keep their computed `grounded`, and the outcome alone tells every
    reader to handle each as an ungrounded finding is (listed, never acted on alone);
  - `partial`: a split diff with a part that failed, the file in `coverage.chunks_failed`;
  - `reviewed`: otherwise.

A run through a fallback sets `fallback: true` with that provider's model and family; a fallback
of the writer's family (`anthropic`) carries the notice FALLBACK_SAME_FAMILY, which every report
and `open-items.md` entry that cites the run repeats.

The output (decision 9, answered A: local only): each document is written to
`~/.local/state/russetleaf/verify/<run_id>.json` (mode 0600), and printed. Nothing is posted to
GitHub: there is no code path here that approves, merges, comments or uploads.

The ledger (another part of the build owns it): `ledger_record()` is the record, the document's
fields except `findings`, as the spec's "The budget meter" sets it, and `run()` hands it to the
`ledger` argument, any object with an `append(record)` method. The command passes the module
`rl_verify.ledger` when it is installed, and nothing otherwise.
"""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, Optional, Protocol

from . import SCHEMA_ID, adapters, changes, classify, policy, prompt, schema

OUTPUT_DIR = Path.home() / '.local' / 'state' / 'russetleaf' / 'verify'
FALLBACK_SAME_FAMILY = "Fallback run, writer's family (Claude)"
UNCONFIRMED = ('The provider did not name the pinned model as the one that answered: each '
               'finding is handled as an ungrounded one is, listed and never acted on alone.')
MAIN = 'origin/main'
SHA = re.compile(r'[0-9a-f]{40}')
URL = re.compile(r'^https?://\S+$')
REPO_LINE = re.compile(r'^[^\s:]+:[1-9][0-9]*(?:-[1-9][0-9]*)?$')


class RunError(Exception):
    """A run refused before any provider is called (exit 2)."""


class Ledger(Protocol):
    def append(self, record: dict) -> None: ...


class Change(NamedTuple):
    diff: str
    paths: list
    base: str        # the base commit
    head: str        # the head commit, or `sha256:<hex>` of a diff file
    body: Optional[str]


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def ledger_record(document):
    """Return the ledger's record of a run: every field of the document except `findings`."""
    return {key: value for key, value in document.items() if key != 'findings'}


def grounded(quotes):
    """A finding is grounded when a quote has a URL or a repository line (`path:line`)."""
    return any(isinstance(quote.get('url'), str)
               and (URL.match(quote['url']) or REPO_LINE.match(quote['url']))
               for quote in quotes)


def findings_from(answer):
    """Return the document's findings from a valid answer, numbered, with `grounded` computed
    from the quotes (never taken from the model)."""
    return [{'id': f'F{number}', **item, 'grounded': bool(grounded(item['quotes']))}
            for number, item in enumerate(answer['findings'], start=1)]


def list_ref(clone, change):
    """Return (commit, None) for the merge gate's paths list, or (None, reason).

    `origin/main`, or for a head commit its merge base with `origin/main`, as the merge gate
    reads the list from the pull request's base branch; never the caller's `--base`."""
    try:
        if SHA.fullmatch(change.head):
            return changes.git(clone, 'merge-base', MAIN, change.head).strip(), None
        return changes.git(clone, 'rev-parse', '--verify', f'{MAIN}^{{commit}}').strip(), None
    except changes.ChangeError as error:
        return None, f'{MAIN} could not be read for the paths list ({error})'


def context_text(repo, change_class, part=None):
    lines = [f'Repository: {repo}',
             f'Class: {"production" if change_class.production else "not production"}, '
             f'kind {change_class.kind}']
    if part:
        lines.append(f'This is one part of a split diff: the file {part}.')
    return '\n'.join(lines)


def base_document(run_id, started, repo, change, change_class, pol):
    main = pol.provider
    return {
        'schema': SCHEMA_ID, 'run_id': run_id, 'started_at': started, 'finished_at': started,
        'repo': repo, 'base': change.base, 'head': change.head,
        'class': change_class.as_json(), 'tier': pol.tier, 'outcome': 'failed',
        'skip_reason': None, 'provider': main.vendor, 'adapter': main.adapter,
        'model': main.model, 'model_confirmed': False, 'model_answered': None,
        'model_family': main.model_family, 'fallback': False, 'tokens': None, 'credits': None,
        'cost_usd': None, 'cost_source': 'unknown', 'findings': [],
        'coverage': {'files_not_reviewed': [], 'chunks_failed': []}, 'notices': [],
    }


def apply_result(document, provider, result, is_fallback):
    document.update({'provider': provider.vendor, 'adapter': provider.adapter,
                     'model': provider.model, 'model_family': provider.model_family,
                     'fallback': is_fallback, 'model_answered': result.model_answered,
                     'model_confirmed': result.model_answered == provider.model,
                     'tokens': result.tokens, 'credits': result.credits,
                     'cost_usd': result.cost_usd, 'cost_source': result.cost_source})
    document['coverage']['chunks_failed'] = list(result.chunks_failed)
    document['notices'].extend(result.notices)
    if is_fallback and provider.model_family == policy.ANTHROPIC:
        document['notices'].append(FALLBACK_SAME_FAMILY)


def finish(document, result):
    """Set the outcome and findings from an adapter's result, validating its answer."""
    if result.budget_refusal:
        document['outcome'] = 'skipped-by-budget'
        document['skip_reason'] = result.budget_refusal
        return
    problems = schema.validate_answer(result.answer)
    if problems:
        document['outcome'] = 'failed'
        document['notices'].append('The answer failed the schema: ' + '; '.join(problems[:5]))
        return
    confirmed = document['model_confirmed']
    document['findings'] = findings_from(result.answer)
    document['coverage']['files_not_reviewed'] = list(result.answer['files_not_reviewed'])
    if not confirmed:
        document['outcome'] = 'unconfirmed-model'
        document['notices'].append(UNCONFIRMED)
    elif document['coverage']['chunks_failed']:
        document['outcome'] = 'partial'
    else:
        document['outcome'] = 'reviewed'


def call_providers(document, pol, request_for):
    """Call the main provider, then each usable fallback while the previous one fails."""
    order = [(pol.provider, False)] + [(item, True) for item in pol.fallback]
    for provider, is_fallback in order:
        if not provider.usable:
            document['notices'].append(f'Fallback passed over: {provider.unusable_reason()}.')
            continue
        if is_fallback:
            document['notices'].append(f'Fallback to provider {provider.name}.')
        try:
            result = adapters.get(provider.adapter).call(request_for(provider))
        except adapters.AdapterError as error:
            result = adapters.Result(error=str(error))
        if result.error is None:
            apply_result(document, provider, result, is_fallback)
            finish(document, result)
            return
        document['notices'].append(f'Provider {provider.name} failed: {result.error}')
    document['outcome'] = 'failed'
    document['notices'].append('Every provider failed: the change is reviewed by hand.')


def write(document, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = output_dir / f'{document["run_id"]}.json'
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        json.dump(document, handle, indent=2)
        handle.write('\n')
    return path


def run(clone, change, pol, repo, caller_class=None, prompts_dir=prompt.INSTALLED_PROMPTS,
        output_dir=OUTPUT_DIR, ledger=None, scan=changes.scan_secrets, run_command=None,
        transport=None, environ=None):
    """Run one review and return (document, path written). Raises RunError before any call
    when the change or the class cannot be used."""
    started, run_id = now(), str(uuid.uuid4())
    ref, patterns_error = list_ref(clone, change)
    patterns = None
    if ref is not None:
        patterns, patterns_error = classify.base_patterns(clone, ref)
    try:
        change_class = classify.classify(change.paths, patterns, change.body, caller_class,
                                         patterns_error)
    except classify.ClassError as error:
        raise RunError(str(error)) from None
    document = base_document(run_id, started, repo, change, change_class, pol)
    runs, rule = policy.decide(change_class, pol.tier)
    if not runs:
        document['outcome'], document['skip_reason'] = 'skipped-by-policy', rule
    else:
        if not pol.provider.usable:
            raise RunError(f'{pol.provider.unusable_reason()}; no provider that has not passed '
                           'the AI provider evaluation procedure is called')
        try:
            scan(change.diff)
            if change.body:
                scan(change.body)
        except changes.ChangeError as error:
            raise RunError(str(error)) from None
        try:
            whole = prompt.build(change_class.kind, change.diff,
                                 context_text(repo, change_class), change.body, prompts_dir)
            parts = [(path, prompt.build(change_class.kind, text,
                                         context_text(repo, change_class, path), change.body,
                                         prompts_dir))
                     for path, text in changes.split_by_file(change.diff)]
        except prompt.PromptError as error:
            raise RunError(str(error)) from None

        def request_for(provider):
            request = adapters.Request(clone=str(clone), prompt=whole, parts=parts,
                                       provider=provider,
                                       answer_schema=str(schema.ANSWER_SCHEMA),
                                       transport=transport, environ=environ)
            if run_command is not None:
                request.run = run_command
            return request
        call_providers(document, pol, request_for)
    document['finished_at'] = now()
    problems = schema.validate_document(document)
    if problems:  # a fault in rl-verify itself; the document still records the run
        document['outcome'], document['findings'] = 'failed', []
        document['notices'].append('The document failed its own schema: '
                                   + '; '.join(problems[:5]))
    path = write(document, output_dir)
    if ledger is not None:
        ledger.append(ledger_record(document))
    return document, path
