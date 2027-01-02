# This program is licensed under the terms of the GNU General Public License v3.0.
"""rl-cross-review: a provider-neutral second verifier (docs/specs/phase-1/rl-cross-review.md).

One command reviews a change (a branch against its base, or a unified diff) with whichever
provider the installed policy names, and prints one findings document in the fixed form
`rl-cross-review/v1` (schema/findings-v1.json), whatever the provider. The result is advice: nothing
here approves, merges, posts to GitHub or counts toward the merge gate.

The modules:
  - cli.py: the entry point (`rl-cross-review`), its arguments and exit codes;
  - changes.py: the input (the diff, the changed paths, the clean-tree check, the split file by
    file, the gitleaks scan);
  - classify.py: the class (production by the merge gate's own matcher and Change section test;
    the kind by the provider evaluation's rules);
  - policy.py: the policy, read only from the installed copy (decision 12, B), the tier table,
    the repository list and the check of the installed copy against `main`;
  - prompt.py: the prompt, read only from the installed copy, with the untrusted blocks marked;
  - schema.py: the JSON Schema subset validator and the two schemas;
  - engine.py: one run, from the class to the document, with the fallback order, the
    `unconfirmed-model` rule, the local output and the ledger record's interface;
  - adapters/: `codex` and `http` (engine `direct`);
  - confine.py: the bubblewrap confinement that sees only one folder, which the `codex` adapter
    runs `codex exec` in (decisions 11 and 13, both answered A);
  - busproxy.py: xdg-dbus-proxy, which filters the session bus passed into that confinement to
    the Secret Service, one proxy per run (decision 19, answered A).
"""

SCHEMA_ID = 'rl-cross-review/v1'
