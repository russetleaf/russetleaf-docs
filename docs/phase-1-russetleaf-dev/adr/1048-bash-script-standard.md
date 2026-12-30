# ADR 1048: One bash script standard for every repo, enforced by checks and agent instructions

- **Status:** Accepted
- **Date:** 2026-11-04
- **Applies to:** every bash script in every RussetLeaf repo
- **Phase:** 1 (this repo now; each code repo from step 1.1). Updates [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) by bringing the `AGENTS.md` and `CLAUDE.md` files forward from Phase 2.

> **Update ([decision log](../plan.md#decision-log), 2026-12-27, the operator's decision):** Claude Code can now read `AGENTS.md` itself, with no `CLAUDE.md`, import or setting, from Claude Code v2.1.277, and by default only when the repository has no `CLAUDE.md`; when both exist it reads only the `CLAUDE.md` files, so the import still loads `AGENTS.md` ([Anthropic](https://code.claude.com/docs/en/memory)). **The one-line `CLAUDE.md` (`@AGENTS.md`) stays in all four repositories for now:** the same page advises keeping it where some sessions cannot read `AGENTS.md` directly (an older version, the built-in plugin disabled, the first session after some upgrades), and a session that silently started without the project's rules would matter most in CI, where the Claude Code GitHub Action runs unwatched. Deleting it once every place Claude Code runs reads `AGENTS.md` natively is [I1-56](../improvements.md#the-list), reviewed by [Phase 2 step 1.1b](../../phase-2-ai-mlops/plan.md#step-11b-agent-workspace-and-guardrails).

> **Update ([decision log](../plan.md#decision-log), 2026-12-29, the operator's decision):** this supersedes the planned deletion in the Update above: **`CLAUDE.md` is kept in all four repositories,** since Claude Code reads `CLAUDE.md`, which is why the import exists, and in `russetleaf-docs` it also holds the rules only Claude Code can follow, below `@AGENTS.md` ([`AGENTS.md` restructure spec](../../specs/phase-1/agents-md-restructure.md#decision-3-of-5-move-the-claude-only-session-mechanics-out-of-agentsmd-and-reorder-what-is-left), decision 3: A; [I1-56](../improvements.md#the-list)). The bash section stays in `AGENTS.md`, which every tool reads.

> **Update (2026-12-29, pending the operator):** the **When to revisit** trigger "More than a handful of repos carry the library" may be met: five repositories now carry identical copies of the shared library. Whether it is met, and what follows, is a decision for the operator, in [Pending decisions](#pending-decisions-2026-12-29-the-shared-librarys-copies) below; until it is answered, this ADR's decision stands unchanged.

## Context

The workstation scripts (`scripts/workstation/setup-ubuntu.sh` and `check-tools.sh`) set the format the project wants for bash: a header block on every function, a fixed layout (`init_script`, `parse_params`, `usage`, the steps, `main`), named exit codes, `--help`, `--verbose` and `--no-color`, a shared library for messages and for error and signal handling, and bats tests plus an end-to-end test in CI. Writing them found real bugs that only tests and a real run caught: a setup script that failed on every second run, and a `sudo` check that failed for a common sudoers setup.

More scripts follow in every repo: CI helpers, CronJob and Job scripts in `russetleaf-gitops`, OpenTofu wrappers in `russetleaf-infra`, runbook automation. Two things would let them drift from the format:

- **Nothing checked the format.** shellcheck finds bugs and shfmt fixes layout, but neither checks the structure (header blocks, required functions and options, exit codes, tests), and nothing ran on commit.
- **Claude does not carry instructions between sessions.** Its memory is tied to the folder a session starts in, so a session in `russetleaf-gitops` would not know about a preference recorded while working in `russetleaf-docs`; and memory is a reminder, not a check.

## Decision

**A written standard and a template:** the [bash script standard](../../standards/bash.md) (the rules and the reasons for each, published on the docs site), and a starter script and test, `scripts/templates/script-template.sh` and `scripts/templates/tests/script-template.bats`, which run and pass every check as they are.

**One shared library, kept here:** `scripts/lib/common.sh` (messages with fixed formats, colors only on a terminal, an ERR trap that reports the failed command, INT and TERM handlers that stop the script, tracing) and `scripts/lib/bats-helpers.bash` (the isolated PATH and stubs for tests). Other repos keep **identical copies** of these, and of the style checker and the hook script (`tools/check_bash_style.py` and `tools/claude_bash_hook.py`, which pre-commit and the hook run locally); CI fails if any copy differs.

**Automatic checks, at three points:**

| Check | Pre-commit | Claude Code hook | CI |
|---|---|---|---|
| shellcheck | Yes | Yes | Yes |
| shfmt `-i 2 -ci` | Yes | Yes | Yes |
| `tools/check_bash_style.py`: the file header, a header block on every function, the required functions and options, an `Exit codes:` section, the shared library, executable, a test for every script | Yes | Yes | Yes |
| bats | No | The edited file's tests | Yes |
| Shared files' copies unchanged (the library, the checker, the hook) | No | No | Yes |

- **Pre-commit:** `.pre-commit-config.yaml` in every repo, with local hooks that use the tools the workstation setup script installs (now including shfmt and bats), so nothing is downloaded.
- **Claude Code hook:** `.claude/settings.json` in every repo runs `tools/claude_bash_hook.py` after Claude writes or edits a shell file. A failure is handed back to Claude (exit code 2) with the exact problem, so it is fixed in the same session.
- **CI:** a **reusable workflow**, `.github/workflows/bash-checks.yml` in this repo, called by every repo and pinned to a commit. One definition, so the checks cannot differ between repos.

**Agent instructions, brought forward from Phase 2:** an `AGENTS.md` in every repo, with a `CLAUDE.md` that imports it. Claude Code loads `CLAUDE.md` at the start of every session in a repo, so the rule ("bash scripts follow the standard, start from the template, pass the checks, have tests") is present without being repeated. [ADR 2004](../../phase-2-ai-mlops/adr/2004-agentic-ai-delivery.md) planned these files for Phase 2's coding agents; they now start in Phase 1.

**Bash only where it fits:** scripts that mostly run other commands are bash; anything that mainly processes data is Python, as the repo's `tools/` are.

## Alternatives considered

- **The written standard alone:** cheapest, but nothing stops drift, and a reviewer has to remember every rule.
- **shellcheck and shfmt only:** catch bugs and layout, but not the structure, which is most of what makes these scripts consistent.
- **bashate** (OpenStack's bash style checker): checks indentation and some style rules, but not this project's structure, and duplicates shfmt for the rest.
- **A shared library as a Git submodule:** one copy instead of identical ones, but submodules complicate cloning, CI and every checkout; a small file copied with a drift check is simpler and fails just as loudly.
- **Publishing the library as a package** (a `.deb` or a release asset fetched at runtime): versioned, but a network dependency for every script, and more machinery than two small files need.
- **Relying on Claude's memory:** works within this repo's folder only, and checks nothing.
- **A Backstage software template** (Phase 1 step 8.3) to scaffold new scripts: a good addition later for new services, but an Advanced step that may not be built; the template file works without it.
- **Following the Google style guide's limit** (rewrite any script over about 100 lines in another language): the workstation setup script is longer, but it is almost entirely calls to apt, curl and other commands, which bash does best. The rule here is about what a script does (running commands, or processing data), not its length.

## Consequences

- Every script in every repo has the same shape, options, exit codes, error handling and tests, and a new one starts compliant from the template.
- Drift is caught three times: at commit, right after an edit by Claude, and in CI.
- A new or changed check reaches every repo through one reusable workflow; each repo picks it up by updating its pin.
- The shared library's copies must be updated together; the drift check makes a forgotten copy fail rather than diverge.
- More checks to maintain: the style checker is a small Python file in this repo, tested by running it against the template and the workstation scripts in CI.
- Committing in any repo now needs the workstation tools (shellcheck, shfmt, bats), which the setup script installs.

## When to revisit

- The style checker's rules start blocking reasonable scripts: change the standard and the checker together.
- More than a handful of repos carry the library: consider publishing it as a versioned package instead of copies.
- Scripts in some repo are mostly data processing: move them to Python rather than bending the standard.

## Open items

- Phase 1 step 1.1: in each code repo, an `AGENTS.md` (with this bash section), a `CLAUDE.md` importing it, `.pre-commit-config.yaml`, `.claude/settings.json` with the hook, copies of `scripts/lib/`, `tools/check_bash_style.py` and `tools/claude_bash_hook.py`, and a call to the reusable workflow.

## Pending decisions (2026-12-29): the shared library's copies

1. **Decision 1 of 1: whether five copies of the library meet the trigger.**

    **The problem.** The trigger under **When to revisit** reads "More than a handful of repos carry the library: consider publishing it as a versioned package instead of copies." On 2026-12-29, the five working repositories (`russetleaf-docs`, `russetleaf-gitops`, `russetleaf-infra`, `russetleaf-llm-summarizer` and `russetleaf-wordpress`) each carry `scripts/lib/common.sh`, with `tools/check_bash_style.py` and `tools/claude_bash_hook.py`, and CI fails any copy that differs. A change to the library is therefore five pull requests. Judging that a met trigger leaves the decision unchanged is the operator's, as is a published package, so the agent records no choice.

    **The standard.** NIST SP 800-218, the Secure Software Development Framework ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf), page 12), PW.4: "Reuse Existing, Well-Secured Software When Feasible Instead of Duplicating Functionality (PW.4): Lower the costs of software development, expedite software development, and decrease the likelihood of introducing additional security vulnerabilities into the software by reusing software modules and services that have already had their security posture checked." PW.4.2: "Create and maintain well-secured software components in-house following SDLC processes to meet common internal software development needs that cannot be better met by third-party software components", with "Example 3: Maintain one or more software repositories for these components." NIST SP 800-53 Rev. 5 ([PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf)), CM-2 a. (page 97): "Develop, document, and maintain under configuration control, a current baseline configuration of the system". No industry standard found that prefers a package over checked copies for a small internal shell library; sources searched: NIST SP 800-218 and SP 800-53 Rev. 5.

    **Options:**

    - **A: the trigger is not met in substance; the copies stay.** What gets built: a decision-log row and this ADR's Update closed; the trigger reworded to name a count (for example, more than seven repositories). Cost: about 0.5 hours, $0. Risk: each library change stays five pull requests, which the drift check keeps from being forgotten. Work later: none. Departure: none.
    - **B: publish the library as a versioned release asset of `russetleaf-docs`,** fetched by each repository at a pinned version with its SHA-256 checksum, and updated by Renovate. What gets built: a release workflow, a fetch step in each repository's setup and CI, and an ADR update. Cost: about 6–10 hours, $0. Risk: a network dependency the ADR's **Alternatives considered** rejected, and a published release asset, which is the operator's to approve. Work later: release upkeep. Departure: from this ADR's decision.
    - **C: keep the copies and automate their update:** a workflow in `russetleaf-docs` that opens a pull request in each repository when the library changes. What gets built: the workflow and a credential that can open pull requests in five repositories. Cost: about 3–5 hours, $0. Risk: a new cross-repository credential and its permissions, the operator's decision. Work later: the credential's rotation. Departure: none from this ADR.

    **Recommendation: A.** PW.4.2 asks for an in-house component maintained in a repository, which `russetleaf-docs` is, and CM-2 a. asks for configuration under configuration control, which each copy is, through its repository's pull requests and the drift check; B and C add a published asset or a credential without a security gain at five repositories.

## References

- Anthropic: ["Hooks reference"](https://code.claude.com/docs/en/hooks) (exit code 2 from a `PostToolUse` hook "Shows stderr to Claude"), checked 2026-12-27
- Anthropic: ["How Claude remembers your project"](https://code.claude.com/docs/en/memory) (`CLAUDE.md` read at the start of every session, imports with `@path`, reading `AGENTS.md`, auto memory kept per repository), checked 2026-12-27
- GitHub: ["Reuse workflows"](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows) (calling a reusable workflow pinned to a commit), checked 2026-12-27
- Google: ["Shell Style Guide"](https://google.github.io/styleguide/shellguide.html) (the 100-line rule), checked 2026-12-27
- OpenStack: ["bashate"](https://docs.openstack.org/bashate/latest/readme.html), checked 2026-12-27
- pre-commit: ["pre-commit"](https://pre-commit.com/) (hooks that run tools already installed on the machine), checked 2026-12-27
