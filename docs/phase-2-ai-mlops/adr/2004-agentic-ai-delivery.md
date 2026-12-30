# ADR 2004: Agentic AI delivery, with least-privilege access and measured results

- **Status:** Accepted; updated by [ADR 1048](../../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md)
- **Date:** 2026-11-02
- **Applies to:** how Phases 2 and 3 are built: the repos, the on-premises cluster, the AWS accounts and the GitHub organization
- **Phase:** 2 (first used here). Phase 3 applies it to AWS infrastructure.

> **Update ([ADR 1048](../../phase-1-russetleaf-dev/adr/1048-bash-script-standard.md), 2026-11-04):** the `AGENTS.md` and `CLAUDE.md` files start in **Phase 1** (in `russetleaf-docs` now, and in each code repo from step 1.1), carrying the bash script standard, so every Claude Code session already starts with the project's rules.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-11-25):** Phase 1's way of working is described as it is practiced: Claude edits the repos through Claude Code, runs the checks, and commits each change after the operator's review; the operator does all work on hardware and accounts. What this ADR adds in Phases 2 and 3 is unchanged: agents working through a step on their own, against its spec.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-01):** Phase 1 stays supervised AI assistance, with two narrow subagents: a read-only **verifier** that checks every procedure against the vendors' documentation before the operator follows it, and a **prep** agent, used only when the operator asks, that builds cluster-free work in its own worktree for review. Their hours are tagged `agents` (and redone work `rework`) in the time tracking, so Phase 1's baseline shows which hours were agent-assisted, and the weekly progress review compares the steps that used them with those that did not.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27, the operator's decision):** Claude Code now reads `AGENTS.md` by itself, from version 2.1.277: a repository with an `AGENTS.md` and no `CLAUDE.md` needs no import or setting; when a repository has both files, Claude Code reads only the `CLAUDE.md` files, so a `CLAUDE.md` that imports `AGENTS.md` still loads both ([Claude Code's memory documentation](https://code.claude.com/docs/en/memory)). **The decision below stands, and the one-line `CLAUDE.md` stays in every repository for now:** some sessions still cannot read `AGENTS.md` directly, and a session that silently lost the rules would matter most in CI, where the Claude Code GitHub Action runs with no one watching it start. Step 1.1b confirms whether the Action's version reads `AGENTS.md` natively, and the files are deleted then ([I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)).

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28, the operator's decision):** the Phase 1 **prep** agent may build a batch of independent steps in parallel, each in its own worktree, once the operator approves the batch, rather than one step at a time. The two agent types, the review of each branch before it becomes a pull request and the `agents` and `rework` tags stay, so Phase 1 remains supervised AI assistance and its baseline still shows which hours were agent-assisted.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28, the operator's decision):** in Phase 1, agents are limited by decisions, not by number. Any number of forks and subagents may run in parallel; the operator keeps every decision on security, departures, hard-to-undo and production changes, money and tools, and scope or schedule, through a full brief, and the agents decide the rest where the operator can overturn it. A third agent, the read-only **reviewer**, checks every prep branch and agent-made pull request before the operator does. Hours keep the `agents` and `rework` tags, so the Phase 1 baseline for the comparison with Phases 2 and 3 still holds.

> **Update ([project review](../../reviews/project-review-2026-12-27.md), 2026-12-27, decisions pending):** two statements below do not yet hold as built or planned. **GitHub:** the official Claude GitHub App has "Contents | Read and write", and GitHub's merge endpoint needs only Contents write access, while the code repositories' rulesets require zero approving reviews, so the Action's app could merge (finding `14b`; decided in [Phase 2 step 1.1b](../plan.md#step-11b-agent-workspace-and-guardrails)). **AWS:** a plan-only role cannot run `tofu plan` without the OpenTofu state passphrase, a secret, and without writing the state's lock object (finding `14e`; decided in [Phase 3 step 0.3](../../phase-3-aws-russetleaf-dev/plan.md#step-03-agent-workspace-and-aws-access)).

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29, the operator's decision):** this supersedes the deletion of `CLAUDE.md` planned in the Update of 2026-12-27. **`CLAUDE.md` is kept in every repository:** Claude Code reads `CLAUDE.md`, which is why the import exists, and Anthropic's page says to "Add any Claude-specific instructions below the import" ([Claude Code's memory documentation](https://code.claude.com/docs/en/memory)). In `russetleaf-docs`, the rules only Claude Code can follow move from `AGENTS.md` to `CLAUDE.md`, below `@AGENTS.md`, under a `## Claude Code` heading, so `AGENTS.md` holds only what every tool and person can follow ([`AGENTS.md` restructure spec](../../specs/phase-1/agents-md-restructure.md#decision-3-of-6-move-the-claude-only-session-mechanics-out-of-agentsmd-and-reorder-what-is-left), decision 3: A; [I1-56](../../phase-1-russetleaf-dev/improvements.md#the-list)). The decision below stands: the instructions every tool reads live in `AGENTS.md`.

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29, the operator's decision):** one exception to "Instructions live in `AGENTS.md`": a multi-step procedure used only in some turns lives in a tool-neutral skill, `.agents/skills/<name>/SKILL.md` (the location Codex reads and the open agent skills standard's layout), with `.claude/skills/<name>` as a symbolic link to it for Claude Code, and `AGENTS.md` keeps one line pointing to it. The first is the `handoff` skill, which holds the chat protocol for giving the operator steps; the rules shared by setup guides and chat hand-offs live in the [documentation style guide](../../standards/documentation.md#setup-guides) ([`AGENTS.md` restructure spec](../../specs/phase-1/agents-md-restructure.md#decision-2-of-6-move-the-hand-off-procedure-into-a-handoff-skill-merged-with-the-style-guides-setup-guide-rules), decision 2: B). The skill stays readable by any tool that follows that standard, so the choice of tool can still change without rewriting the instructions; if a trial shows Claude Code does not list a linked skill, the files go to `.claude/skills/` instead (option A).

> **Update ([decision log](../../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29, the operator's decision):** the Scope's "**may not** [...] merge pull requests" is narrowed to production changes. **Agents merge a non-production pull request once every required check passes; the operator merges every production change,** as [ADR 1063](../../phase-1-russetleaf-dev/adr/1063-change-management.md) and the pull-request template define it (a filled **Change** section). `AGENTS.md` states the line once, tool-neutral, as an **Always** and a **Never** rule, and for Claude Code the guard hook, `tools/claude_guard_hook.py`, gains a check that refuses `gh pr merge` on a pull request whose **Change** section is filled, so the line is enforced downstream of the model, alongside the `main` rulesets' required checks ([`AGENTS.md` restructure spec](../../specs/phase-1/agents-md-restructure.md#decision-5-of-6-adr-2004-says-agents-may-not-merge-pull-requests-agentsmd-has-agents-merge-them), decision 5: A). The same question, raised as row 150 of the decision queue, is answered the same way. The Scope sentence below and option A's wording on parallel agents are matched when the restructure is built ([I1-216](../../phase-1-russetleaf-dev/improvements.md#the-list)); until then, this note governs where they differ. Phase 2 step 1.1b decides the Claude Code GitHub Action's own merge path under the same line.

## Context

Phase 1 is built with supervised AI assistance (Claude edits the repos through Claude Code, and the operator reviews every change and does all work on hardware and accounts), not with autonomous agents. Phases 2 and 3 are built with **AI coding agents** (for example Claude Code): agents that read the repo, edit files, run tools and tests, and iterate on their own until a task's checks pass.

Agents speed up work that has fast, objective checks (code, OpenTofu, manifests, tests) and help less with hardware, waiting and debugging the live environment. They also bring risks a careful team manages: broad credentials, unreviewed changes, prompt injection through content the agent reads, and plausible-looking mistakes in security-sensitive configuration. Building Phases 2 and 3 this way, with Phase 1 as a baseline, shows how agents can be used safely on DevOps and MLOps work and what they change.

## Decision

- **Tools:** **Claude Code** as the coding agent, used interactively on the workstation, where its permission settings enforce the rules below; and the **Claude Code GitHub Action** for small, well-specified tasks that run in CI and return as pull requests. Instructions live in `AGENTS.md`, a format most coding agents read, so the choice of tool can change without rewriting them. Agents that **operate** the cluster, rather than build it, are a separate decision ([ADR 2006](2006-ai-operations-assistant.md)).
- **Scope:** agents may write and change code, OpenTofu, manifests, policies, tests and documentation, and run local tools and tests. They **may not** apply infrastructure changes, merge pull requests, change GitHub or AWS settings, or read secrets.
- **One step per agent session, with the step spec as the contract:** the operator writes or approves the step's spec ([`docs/specs/TEMPLATE.md`](../../specs/TEMPLATE.md)) first; its acceptance criteria tell the agent when it is done; the agent works on a branch and opens a pull request.
- **Sandbox first:** agents iterate against local environments (kind or Talos in Docker, Moto, the mock LLM, the Docker Compose demo), never against production.
- **Least-privilege identities for agents:**
    - **GitHub:** commits on branches and pull requests only; branch protection requires the operator's review; no admin or settings access.
    - **Kubernetes (on-premises):** the **read-only** role ([ADR 1033](../../phase-1-russetleaf-dev/adr/1033-identity-and-access.md)), with no access to Secrets, through its own short-lived kubeconfig.
    - **AWS (Phase 3):** a **plan-only** role (read access plus the OpenTofu state lock), so an agent can run `tofu plan` but never `apply`; applies go through the human-approved `apply` environment.
    - **No secrets in the agent's context:** `.env` files, kubeconfigs with write access, talosconfigs and credentials are excluded through the agent's permission settings.
- **Agent instructions in every repo:** an **`AGENTS.md`** (the conventions, how to run the checks, what the agent must not do), with a `CLAUDE.md` that imports it, so instructions are versioned and reviewed like code.
- **Prompt-injection precautions:** agents do not fetch arbitrary web content while credentials are loaded; new dependencies, Actions and images an agent adds are reviewed and pinned like any other.
- **Review and CI as the safety net:** every agent pull request runs the same checks as human ones (tests, the evaluation gate, Checkov, Kyverno tests, the docs checks), and the operator reviews IAM, policies, network rules and anything touching secrets line by line.
- **Measurement:** the progress checklists record, per step, **who did the work** (agent, operator or both) and **review findings** (problems caught in review or CI that the agent missed); actual hours are compared with the estimates and with similar Phase 1 work; each milestone retro has a section on the agents; Phase 2 ends with a written account of the results.

## Alternatives considered

- **No agents (conversation only, as in Phase 1):** lowest risk, but slower on code-heavy work, and it gives no way to compare delivery with and without agents against Phase 1's measured hours.
- **A general personal-assistant agent** (for example, OpenClaw): broad access to the machine it runs on and community skills, a poor fit for a workstation that holds cluster and AWS credentials.
- **Agents with broad access** (admin credentials, able to apply and merge): fastest, but one confused or injected agent can damage the cluster or the AWS accounts; not acceptable for infrastructure.
- **Agents only in CI** (for example, bots that open pull requests): safe and auditable, but limited to narrow tasks; interactive agent sessions with local tools cover far more of the work.

## Consequences

- Faster code-heavy steps (a rough expectation is 10–30%; the checklists record the actual effect), with the operator's review time as the main limit.
- One extra setup step per phase for the agents' identities, instructions and sandbox.
- A measurable record of what agents did, what review caught, and how the results compare with Phase 1.

## When to revisit

- Review findings stay high for a kind of work: stop using agents for it, or tighten its spec and checks.
- Agent tooling gains reliable, auditable permission controls for live environments: consider letting agents run read-only diagnostics on the cluster during incidents.
- NIST publishes the final version of the draft Super Intelligence Risk Management Framework (SI RMF) 2.0, released on December 9, 2026 as the first update to the 2023 AI RMF ([NIST AI RMF Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/), [draft](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf)): check this ADR's controls, and the GOVERN 3.2 and MANAGE 2.4 passages its pending decision quotes, against the final text.

## Open items

- Phase 2 step 1.1b: also install the Claude Code GitHub Action in `russetleaf-llm-summarizer` and `russetleaf-gitops`, pinned by commit SHA, with job-level permissions limited to `contents`, `pull-requests` and `issues` write, branches under `agent/claude/`, and pull-request-only output. Which GitHub App it runs as, and what stops it merging, is decision 1 of the [step 1.1b spec](../../specs/phase-2/1.1b-agent-workspace.md#decisions) ([project review](../../reviews/project-review-2026-12-27.md) finding `14b`), pending the operator; "it can never merge" holds only once that is answered.
- Phase 2 step 1.1b: agent workspace, identities and `AGENTS.md`, each repository keeping its `CLAUDE.md` import (the Update of 2026-12-29); step 5.3: the write-up.
- Phase 3 step 0.3: how agents see an OpenTofu plan without holding the state passphrase or writing the state's lock, which may replace the plan-only AWS role (decision 1 of the [step 0.3 spec](../../specs/phase-3/0.3-agent-workspace-and-aws-access.md#decisions), [project review](../../reviews/project-review-2026-12-27.md) finding `14e`), and whether agents read the EKS cluster (its decision 2); both pending the operator.
- The wording "one step at a time" in the plans and this ADR: a decision pending the operator, below ([project review](../../reviews/project-review-2026-12-27.md) finding `13b`).

### Pending decision: agents working in parallel

The decision the operator has not answered yet, from the [project review](../../reviews/project-review-2026-12-27.md)'s finding `13b` (2026-12-28). The quotes were read on 2026-12-28, and the OWASP and NIST pages again on 2026-12-29.

1. **Decision 1 of 1: whether the plans and this ADR describe agents working in parallel** (pending).

    **The problem.** Since the decision log's rows of 2026-12-01 and 2026-12-28, and `AGENTS.md`'s rule "Agents are limited by decisions, not by number", many agents work at once: the prep agent builds several independent steps in parallel, each in its own worktree, and any number of forks and subagents run, while the operator keeps every reserved decision. The documents that set the way of working still describe a serial practice, so a reader can take "one step at a time" either as a rule for one step's own work (build, test, fix, commit before it closes) or as a rule that only one step is under way at any moment:

    - the [Phase 1 plan](../../phase-1-russetleaf-dev/plan.md#how-to-use-this-plan-with-claude): "**One step at a time.** Build it, run the step's test, fix, commit. Do not start the next step until the test passes." and "Claude does not work through a step on its own.";
    - the [Phase 2 plan](../plan.md): "Work the same way as in Phase 1 [...] one step at a time";
    - the [Phase 3 plan](../../phase-3-aws-russetleaf-dev/plan.md#how-to-use-this-plan-with-claude): "**One step at a time.** Build it, run the step's test, fix, commit, and **tear down** anything expensive before ending the session.";
    - this ADR's Decision: "**One step per agent session, with the step spec as the contract**", and its Update of 2026-12-01: "a **prep** agent, used only when the operator asks", which the Updates of 2026-12-28 replaced without saying so.

    **The standard:**

    - OWASP Top 10 for LLM Applications 2025, LLM06:2025 Excessive Agency ([page](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)): "Excessive Agency is the vulnerability that enables damaging actions to be performed in response to unexpected, ambiguous or manipulated outputs from an LLM". Its root causes, as the page lists them:

        > The root cause of Excessive Agency is typically one or more of:
        >
        > - excessive functionality;
        > - excessive permissions;
        > - excessive autonomy.

        Its prevention list includes "Limit the permissions that LLM extensions are granted to other systems to the minimum necessary" and "Utilise human-in-the-loop control to require a human to approve high-impact actions before they are taken."
    - NIST AI Risk Management Framework (AI 100-1), core ([page](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/)), GOVERN 3.2: "Policies and procedures are in place to define and differentiate roles and responsibilities for human-AI configurations and oversight of AI systems."; MANAGE 2.4: "Mechanisms are in place and applied, and responsibilities are assigned and understood, to supersede, disengage, or deactivate AI systems that demonstrate performance or outcomes inconsistent with intended use." The same page's notice states: "On December 9, 2026, NIST released the draft Super Intelligence Risk Management Framework (SI RMF) 2.0, the first update to the 2023 AI RMF." ([draft](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf)); this brief rests on AI 100-1, and the draft is a revisit trigger under "When to revisit", above.
    - Neither source limits how many agents run at once. Both place the control on what an agent may do, who approves high-impact actions, and written roles and a way to stop an agent.

    **Options:**

    - **A. Update this ADR and the plans to the current practice.** The plans' bullet becomes one rule with a single reading: each step is built, tested, fixed and committed before it closes, and a step that depends on another starts only once that step's test passes; independent steps may be built in parallel, each in its own worktree, with the operator keeping the decisions `AGENTS.md` reserves. The Phase 1 plan's "Claude does not work through a step on its own" names the prep agent's batches; this ADR's Decision reads "one step per agent session, with several sessions on independent steps in parallel", and its 2026-12-01 Update is marked as replaced by the Updates of 2026-12-28. Cost: about 1 hour, no money. Risk: low; the text follows what `AGENTS.md` and the decision log already require. Work left for later: none; Phase 2 step 1.1b applies it to the Phase 2 agents' identities. Departure: none; it removes the disagreement between the documents.
    - **B. Return to one step at a time.** Only one step is under way at any moment, and the prep agent builds one step when the operator asks; `AGENTS.md`'s agents rule, `.claude/agents/prep.md` and the "Background work is paced to the usage windows" rule (named "Background capacity is kept full" until 2026-12-29) are reverted, and the decision log records the reversal. Cost: about 2 hours to revert, and a schedule cost: the roadmap of 2026-12-28 dates the remaining steps at about 58 hours a week, part of which is agent work in parallel, so the milestones would move later and need a re-baseline. Risk: low for security; the operator again waits on agent work. Work left for later: the re-baseline. Departure: reverses the operator's decisions of 2026-12-28.
    - **C. Record the practice as a departure, and leave the text.** A decision-log row states that Phase 1's practice departs from the plans' "one step at a time" and this ADR's Decision, which stay as written. Cost: about 0.5 hours. Risk: the two readings remain, so a later session or a person following the plan can stop parallel work, or run dependent steps together, depending on which reading it takes. Work left for later: the same question again at Phase 2 step 1.1b. Departure: from the plans and this ADR, recorded.

    **Recommendation: A.** The quoted sources set the control on approval of high-impact actions and on written roles ("define and differentiate roles and responsibilities for human-AI configurations"), not on the number of agents, and the project already has that control in `AGENTS.md`'s reserved decisions, the read-only reviewer and the rule that agents never merge a production change. Writing it once in the plans and this ADR gives GOVERN 3.2's roles a single statement, and keeps the part of "one step at a time" that still matters: a step's test passes before anything that depends on it starts.

## References

- Agentic AI Foundation: ["AGENTS.md"](https://agents.md/), checked 2026-12-27
- Anthropic: ["Claude Code GitHub Actions"](https://code.claude.com/docs/en/github-actions), checked 2026-12-27
- Anthropic: ["Configure permissions"](https://code.claude.com/docs/en/permissions), checked 2026-12-27
- Anthropic: ["How Claude remembers your project"](https://code.claude.com/docs/en/memory), checked 2026-12-27 <!-- style: allow -->
- NIST: ["AI RMF Core"](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) (AI 100-1, GOVERN 3.2 and MANAGE 2.4; the notice of the draft SI RMF 2.0 of December 9, 2026), checked 2026-12-29
- OWASP: ["LLM06:2025 Excessive Agency"](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/), checked 2026-12-29
