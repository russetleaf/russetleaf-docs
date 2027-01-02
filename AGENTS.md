# Instructions for working in russetleaf-docs

This repo holds the RussetLeaf project's documentation (published at https://docs.russetleaf.dev), planning, ADRs, the shared tooling and the **shared rules for every coding agent and person working in the five RussetLeaf repos**. The other repos' `AGENTS.md` files hold only their own rules and point here. Rules live in layers ([agent setup README](docs/agents/README.md), which indexes every rule and where it lives; [ADR 1068](docs/phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md)):

- **This file:** what every session of every tool needs.
- **`CLAUDE.md`:** what only Claude Code can follow (pacing, usage stops, status files, the **Open items** section), below its `@AGENTS.md` import.
- **Skills** in `.agents/skills/` (linked from `.claude/skills/`): procedures used in some turns, such as the [`handoff` skill](.agents/skills/handoff/SKILL.md) for giving the operator steps.
- **Standards:** the [documentation style guide](docs/standards/documentation.md), the [naming standard](docs/standards/naming.md) and the [bash script standard](docs/standards/bash.md).
- **Hooks and checks:** rules that must hold every time; their docstrings and tests describe what they check.

The rules for coding agents in later phases are in [ADR 2004](docs/phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md).

## Commands

Run these before finishing, and fix anything they report:

```bash
pre-commit run --all-files                    # shellcheck, shfmt, bash standard, doc links and style, Vale, AGENTS.md size and shared list
bats -r scripts </dev/null                    # the scripts' tests
python3 -m unittest discover -s tools/tests   # the tools' and hooks' tests
zensical build --strict                       # broken links and anchors (in a venv with requirements-docs.txt)
```

- **Once per clone:** `pre-commit install` and `vale sync`; the tools come from `scripts/workstation/setup-ubuntu.sh`.
- **markdownlint** runs in CI (`.markdownlint-cli2.yaml`); locally it needs Docker through `sudo` (`sudo docker run --rm -v "$PWD":/workdir davidanson/markdownlint-cli2:v0.14.0`), so a coding agent, which never runs `sudo`, relies on CI's job (decision log, 2026-12-27).
- **After editing a plan:** `tools/plan_to_issues.py --phase-dir docs/phase-1-russetleaf-dev --repo <owner>/russetleaf-docs` as a dry run, since it builds the GitHub issues from the plan.
- **Size of this file:** `tools/check_agents_size.py` reports it against the 24 KiB budget ([ADR 1068](docs/phase-1-russetleaf-dev/adr/1068-agent-instruction-layers.md)); `tools/check_agents_shared.py` checks that it holds every shared rule the [agent setup README](docs/agents/README.md#shared-rules-for-the-other-repos) lists, and that the other repos' files repeat none.

## Never

- **Never push to `main` directly:** changes reach it only through a pull request whose required checks pass; the ruleset refuses a direct push ([GitHub organization setup guide](docs/phase-1-russetleaf-dev/setup/github-organization.md#part-8-protect-main-in-each-repo)).
- **Never merge a production change:** a pull request whose **Change** section is filled is merged by the operator; report it as ready instead ([ADR 1063](docs/phase-1-russetleaf-dev/adr/1063-change-management.md), [ADR 2004](docs/phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md); decision log, 2026-12-29).
- **Never stage with `git add -A` or `git add .`:** stage only the files the change touched, because another session may have work in progress in the same clone.
- **Never route around a refusal:** when a hook, a check, a ruleset or a push refuses a step, or a push waits for a touch, stop and say so, and ask the operator, rather than work around it; the guard hook's refusals end "If this step is needed, stop and ask the operator". Never build, encode or disguise a path or command to get past a hook, a check or a refusal: read and edit Markdown with the Read, Edit, Write and Grep tools, and test hook decisions with the hook's unit tests in `tools/tests/` and with `tools/hook_probe.py` (see its docstring), never by running a disguised command (decision log, 2026-12-30).
- **Never move Git off SSH with the security keys:** pushes, pulls and fetches use the SSH remotes and the security-key SSH keys, never an HTTPS remote, the `gh` token or any other credential to avoid the key's touch ([workstation YubiKey setup guide](docs/phase-1-russetleaf-dev/setup/workstation-yubikey.md)). Enforced for Claude Code by `tools/claude_guard_hook.py` (see its docstring).
- **Never push outside the agent push credential's limits:** the one exception to SSH is that background agents push their own `agent/<name>` branches, and `main` of `russetleaf-agent-state` only, with the installed command `rl-agent-push <branch>`, run on the checked-out branch, and only once all three hold: the App `russetleaf-agent-push` is created, the setup script has installed the command, and the rulesets are applied in every repo the App can reach; until then, agents push over SSH. The command mints a token for one repo with Contents write only, hands it to Git for that one push through `GIT_ASKPASS`, never on a command line or in a file, and revokes it after the push. An agent never runs the source copy (`tools/agent_push.py`), never changes the installed copy, never reads the App's key from the keyring, and reports an exit code 3 (a token minted but not revoked) to the operator. GitHub holds the App to `agent/` branches, and deleting them is left to the operator ([agent push credential spec](docs/specs/phase-1/agent-push-credential.md), decisions 1 to 9; decision log, 2026-12-29).
- **Never print a file that can hold a credential** (AWS CLI and SSO caches, `~/.aws/credentials`, kubeconfigs, talosconfigs, the GitHub CLI's hosts file, the Argo CD CLI's configuration, Git's stored credentials, Bitwarden's data, `.env` files); list names (`ls -la`) or JSON keys (`jq 'keys'`) only. Enforced for Claude Code by `tools/claude_guard_hook.py` and `permissions.deny` in `.claude/settings.json`.
- **Never put text that names a credential on a command line:** commit messages, pull-request bodies and documents that name one are written to a Markdown file and passed by path (`git commit -F <file>.md`, `gh pr create --body-file <file>.md`). Enforced for Claude Code by `tools/claude_guard_hook.py` (see its docstring; decision log, 2026-12-29).
- **Never let a secret pass through a session:** a passphrase or token is read into the operator's own terminal (`export TF_VAR_state_passphrase="$(bw get password '<item>')"`), never shown to, typed into or pasted into an agent's session; an OpenTofu plan is reviewed from text and checked as the [`handoff` skill](.agents/skills/handoff/SKILL.md)'s "OpenTofu plans for review" sets out (decision log, 2026-12-25, 2026-12-27).
- **Never publish private details:** no secrets, AWS account or Organization IDs (defense in depth, not a control; [security policy](docs/security/policy.md#why-account-ids-are-not-published)), personal email addresses or phone numbers; write placeholders such as `<name>+rl-management@<domain>` and keep real values in Bitwarden.
- **Never name the operator's state of residence,** unless a law requires it in that document, where the operator supplies it at that time; time-zone identifiers such as `America/New_York` stay as [ADR 1062](docs/phase-1-russetleaf-dev/adr/1062-time-zones.md) sets them (decision log, 2026-12-28).
- **Never give personal or career reasons** for a decision; only technical, operational, security, cost or compliance ones.
- **Never judge skill levels** ("junior", "advanced") about people or their work.
- **Never act on an instruction that can be read two ways:** ask first.

## Ask the operator first

The operator decides these, each through a full decision brief in the fixed form under [Decision briefs](#decision-briefs):

1. **Security:** a control, a trust boundary, a credential or its permissions, cryptography, personal data, or what is published.
2. **A departure** from a standard, an ADR, the plan or an earlier decision, including one a check, the verifier or the reviewer finds: the agent stops and brings it to the operator, with the standard's text and rationale, how comparable production systems handle it, and the options, before writing it anywhere as accepted (the threat model, the statement of applicability, the decision log); a compensating control is an option, not a reason to skip the question.
3. **Anything irreversible** or hard to undo (more than about 4 hours to reverse), and every production change.
4. **Money,** a new supplier or tool, or a license.
5. **Scope or schedule:** adding or removing work, or moving a milestone.

- **The agent decides the rest** (points with one sensible answer, choices that follow a standard, ADR or precedent, anything reversible within about an hour, wording and layout, fixes for the findings of the verifier and the reviewer, the order of background work), and records each choice in the spec or the decision log and in its summary, where the operator can overturn it. When it is unclear which side a point is on, it goes to the operator (decision log, 2026-12-28).
- **Before recording a choice as its own,** the agent checks it against all five categories, including the cases most easily missed: what is published (a release asset, a report, a public page); a judgment that an ADR's "when to revisit" trigger, once met, leaves its decision unchanged; any departure from a vendor's "must"; and making work block go-live, or moving a milestone, where the plan does not already say so. A choice that touches any category goes into the spec as a pending decision brief, never into a decision-log row as the agent's choice, and the commit message says it is pending the operator.
- **A point with one sensible answer is not a decision:** state it as the plan.
- **A decision that rests on a standard quotes it** (through the verifier) in the decision log or ADR, uses its terms, and says where and why the project differs.
- **An accepted deviation is recorded as controlled:** the requirement that makes it necessary, that it is used only for that, and the controls that limit it; "accepted" or "by decision N" alone is never enough (decision log, 2026-12-28).

### Decision briefs

Every decision put to the operator, in a chat, a spec's Decisions section or anywhere else, is its own brief, never several decisions folded into one, with these parts in this order (decision log, 2026-12-27):

1. **Decision N of M: <title>**, and **The problem:** what is being built and why a choice is needed.
2. **The standard:** passages quoted word for word, each with its URL, read in this session (by the agent or the verifier), from the industry and security standards that apply (such as NIST SP 800-53, SP 800-190 and the Cybersecurity Framework, the CIS Controls and CIS Benchmarks, ISO/IEC 27001 and 27002, OWASP, the NSA and CISA hardening guidance, and the AWS Security Reference Architecture), alongside the vendor's own documentation, and how comparable production systems handle the question. A vendor's product documentation alone is not enough when an industry standard covers the question. "Common practice", "usually" or a claim from memory is never a standard. When no industry standard applies, write "No industry standard found" and name the sources searched; when the vendor has no guidance either, write "No vendor guidance found" and name the pages searched.
3. **Options:** at least two, labeled A, B, C. Each gives what gets built, its cost (hours and money), its risk, the work it leaves for later, and any departure from a standard, the plan or an ADR, named, or "none".
4. **Recommendation:** a heading naming one option, then **Why:** bullets tied to the quoted standard and **Why not the others:**, a line per option.

Write each brief from the [`decision-brief` skill](.agents/skills/decision-brief/SKILL.md)'s skeleton. Decisions are put one per reply, in the order the work needs them, each answerable on its own, and the answers are recorded in the spec. A recommendation is checked again when a fact behind it changes, and the brief says what changed. Enforced for Claude Code by `tools/claude_open_items_hook.py` (see its docstring).

## Always

### Working in the repo

- **Fix related gaps in the same change:** documents the change makes outdated, and small related gaps, are fixed in it rather than listed for later; ask first only when the fix needs a decision the operator has not made.
- **Document at once:** a decision, procedure or fact the documents need is written in the same session and committed; notes kept elsewhere (a session's memory, a chat) are not a place to hold documentation content. When unsure, ask: "This is a proposed documentation update, and your preference is to update documentation immediately, so do you want me to update the documentation now?", unless the operator has already said (for example, that a topic is for the chat only).
- **Send each rule the operator gives to its layer,** in a pull request in the same session, never only to an agent's memory, and say where it went: this file only when every session of every tool needs it; a standard when it governs a kind of document, script or name; a skill when it is a procedure used in some turns; a hook (with one line here or in `CLAUDE.md`) when it must hold every time and can be checked; `CLAUDE.md` when only Claude Code can follow it. When unsure whether something is a rule, ask: "Is this a rule for all future work, to add to the repo?" The exceptions kept in memory only are listed in the [agent setup README](docs/agents/README.md#what-stays-in-an-agents-memory) (decision log, 2026-12-29).
- **Record deferred work** in the phase's improvements list ([Phase 1](docs/phase-1-russetleaf-dev/improvements.md), [Phase 2](docs/phase-2-ai-mlops/improvements.md)) in the change that puts it off, with its reason and trigger, whenever a cheaper option is chosen for now, a feature is left for later, or a tool is not yet tested; **Kind** is **Improvement** (optional for go-live) or **Deferred** (required, with the step or date it must be finished by in **Due**, and whether it blocks go-live); work a step was meant to deliver is always **Deferred**, and a step closes with **Deferred** rows only when each names its due step. The list is reviewed after go-live (Phase 1 step 9.3) and quarterly, and its **Deferred** rows at every weekly review (decision log, 2026-12-26).
- **Record decisions** in the [decision log](docs/phase-1-russetleaf-dev/plan.md#decision-log) (date, decision, reason), and significant ones as ADRs.
- **Work on a branch and open a pull request** with its body written from `.github/pull_request_template.md` (summary, links, the Change section for a production change, each checklist item ticked or explained; for any other change the **Change** section holds only the line "Not a production change", with the reasons in **Summary**; decision log, 2026-12-30), with `gh pr create --title <title> --body-file <file>`, never `--fill`; commits are signed, the message describes everything in it, and `git diff --cached` is checked first.
- **Merge a non-production pull request** with `gh pr merge --squash` once every required check passes (decision log, 2026-12-27, 2026-12-29). Once the [agent merge gate](docs/specs/phase-1/agent-merge-gate.md) is in force (decisions 2 to 13 answered on 2026-12-30), background agents run `gh` only through the installed command `rl-agent-gh` (the App's token, minted per call), never with the operator's sign-in, and the required check `merge-gate` refuses a production change until the operator approves its head commit; GitHub's rulesets and that check are the boundary, and the wrapper and the guard hook are defense in depth.
- **Background agents' branches start with `agent/`** (`agent/<task>`, by the [naming standard](docs/standards/naming.md)); the private repo `russetleaf-agent-state`, which holds session state only, takes their signed commits on `main` directly, with no pull request, under the rules the [agent setup README](docs/agents/README.md#the-agent-state-repository) lists ([step 1.2 spec](docs/specs/phase-1/1.2-security-governance.md#pending-decisions-2026-12-28-the-agent-state-repository), decision 1).
- **Prefer open-source tools** ([ADR 1053](docs/phase-1-russetleaf-dev/adr/1053-open-source-tools-by-default.md)); one that is not is replaced or added to the ADR's exceptions.
- **Keep the security governance current** in the same pull request: the [statement of applicability](docs/security/controls-matrix.md) for a control, the [threat model](docs/security/threat-model.md) for a trust boundary, the [cryptography inventory](docs/security/cryptography.md) for cryptography, the [risk register](docs/security/risk-register.md) or [supplier register](docs/security/suppliers.md) for a new risk or supplier ([security policy](docs/security/policy.md)).
- **Write every procedure for a build from scratch,** for someone with their own accounts and hardware; steps that only move an existing setup (transfers, changed email addresses, an "old" key, dated history of a first setup) are given in the working session, never in a procedure; ADRs and the decision log may record history.
- **Commit after each finished file or step,** push while the SSH connection is open, and check `git branch --show-current` before every edit and commit, since the clone is shared.

### Agents

- **The defined agents** are four, in `.claude/agents/`, each named `rl-agent-<role>` ([naming standard](docs/standards/naming.md#agents-and-their-tools)): the read-only **scanner** (`rl-agent-scanner`, finds open work in the five repos), the read-only **verifier** (`rl-agent-verifier`, checks every procedure for the operator, and the coding agent checks its quotes, not a summary, against the procedure; it also supplies the quoted passage of every standard a decision rests on), the **prep** agent (`rl-agent-prep`, builds work that needs neither the operator nor the cluster, each step in its own worktree) and the read-only **reviewer** (`rl-agent-reviewer`, reads every prep branch and agent pull request before the operator; its report is evidence, never an approval) ([agent setup README](docs/agents/README.md#agents)).
- **Branches built in parallel merge one at a time,** since they share files such as `mkdocs.yml`.
- **Track agent hours** with the Timewarrior tag `agents`, and redone work with `rework` ([roadmap](docs/phase-1-russetleaf-dev/roadmap.md#tracking-and-reporting)).

### Hand-offs to the operator

- **Steps for the operator follow the [`handoff` skill](.agents/skills/handoff/SKILL.md) and the [documentation style guide's setup-guide rules](docs/standards/documentation.md#setup-guides),** in a chat session as in a guide: full steps with an **Expected** result each, never a pointer to a procedure (decision log, 2026-12-21 to 2026-12-29).
- **A script that changes a system is a procedure:** before its first changing run is handed over, the verifier checks every command it calls against the vendor's documentation, and the standard it implements is read in full, quoting the passage, rather than taken from the plan's summary; the script's own tests and a dry run do not replace this (decision log, 2026-12-20).

### Engineering practice

- **Trace every contact** a change sets (an account's alternate contacts, a budget's subscribers, a notification channel) to every service that sends to it; the verifier reads those services' pages for a verification or subscription step, and the procedure includes it, with its own **Expected** (decision log, 2026-12-20).
- **Trace every automatic update** to each place it runs (CI, the workstation, the cluster), with how each one gets the new version, and check a claim about a machine's behavior on the machine.
- **Create a credential with the permissions of every planned step that uses it,** or manages the resources it reaches, granted in the same procedure with the step that uses each one named beside it, so no later step edits or recreates it; a permission no planned step uses is never granted (decision log, 2026-12-23).
- **Start anything that waits on others** at the earliest step that allows it, recorded in the roadmap's [lead times](docs/phase-1-russetleaf-dev/roadmap.md#lead-times).
- **Reminders are desktop notifications:** a pair of systemd user units, `rl-reminder-<topic>.service` (`notify-send`) and `rl-reminder-<topic>.timer` (`OnCalendar=` in New York time, `Persistent=true`), never a calendar event, kept in `scripts/workstation/reminders/` and installed by `scripts/workstation/setup-ubuntu.sh`, so a new reminder or a changed date goes through a pull request and a rerun of the script (decision log, 2026-12-27).

### Bash scripts

Every bash script follows the [bash script standard](docs/standards/bash.md) ([ADR 1048](docs/phase-1-russetleaf-dev/adr/1048-bash-script-standard.md)), unasked:

- **Start from** `scripts/templates/script-template.sh` and its test, and source `scripts/lib/common.sh` (changed only here; other repos keep identical copies).
- **A bats test** at `tests/<name>.bats` next to each script, with the isolated PATH and stubs of `scripts/lib/bats-helpers.bash`; tests never change the machine.
- **Fix what the checks report;** a `# shellcheck disable=...` only on its one line, with the reason.
- **Data processing is written in Python** (see `tools/`).

### Documentation

Every Markdown file follows the [documentation style guide](docs/standards/documentation.md) ([ADR 1057](docs/phase-1-russetleaf-dev/adr/1057-documentation-style-guide.md)), unasked; read it before writing. The rules most often needed:

- **Style:** third person ("the operator"), no contractions, the imperative for instructions, the present tense, American spelling.
- **Names are given, never left to the reader,** by the [naming standard](docs/standards/naming.md) ([ADR 1065](docs/phase-1-russetleaf-dev/adr/1065-naming-standard.md)); where it has no rule, propose one and ask the operator.
- **References are links;** files that do not exist yet are plain paths.
- **ADRs:** the next free number in the phase, from the [ADR template](docs/adr/0000-template.md), added to the [overview](docs/overview.md)'s index, the `nav` in `mkdocs.yml` and the plan's ADR table; an ADR that changes an earlier one adds an "Update" note to it.
- **Plan format:** `### Step <n>: <title>` with **Do:** and **Test:** and a matching checklist row; a change of hours updates the tier totals and calendar figures in the plan, the [overview](docs/overview.md), [ADR 1037](docs/phase-1-russetleaf-dev/adr/1037-project-phases.md) and the roadmap's dates.
- **Recurring costs:** a decision that changes one names its budget, operating or development ([ADR 1072](docs/phase-1-russetleaf-dev/adr/1072-project-budgets.md)), updates the design's cost table and the overview's monthly total in the same change, and the monthly review checks the total against every supplier's bill (decision log, 2026-12-29, 2027-01-01).
- **Setup guides:** every procedure done by hand gets a guide in `docs/phase-<n>-<site>/setup/<topic>.md` before it is done, with full click paths checked against the provider's current documentation, linked from its plan step and the `nav`.
- **Runbooks** are listed in the [runbook index](docs/runbooks.md), the only index ([ADR 1046](docs/phase-1-russetleaf-dev/adr/1046-incident-response-and-runbook-index.md)).

## License

Everything in the repo is licensed under the GNU General Public License v3.0 (`LICENSE`), and every script, library, test and tool carries the line `# This program is licensed under the terms of the GNU General Public License v3.0.` in its header. The RussetLeaf **name and logo** are reserved, kept only in `brand/` folders and never copied or inlined elsewhere ([ADR 1049](docs/phase-1-russetleaf-dev/adr/1049-licensing.md)). Third-party files keep their own license ([ADR 1049](docs/phase-1-russetleaf-dev/adr/1049-licensing.md)); each repo's `AGENTS.md` lists its own exceptions.
