## Summary

<!-- What the change does and why, in a few sentences. -->

## Links

- **Issue:** <!-- "Closes #<number>" for this repo's issue; "none" if there is none -->
- **Spec:** <!-- the link to docs/specs/phase-1/<step>-<name>.md; "none" if the change has no spec -->

## Change

A change to the reusable workflows, this repo's workflows, the Renovate preset or the shared scripts is a production change ([ADR 1063](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1063-change-management/)), and so is a pull request that records a production change made by hand: a setup guide or runbook updated for a console, router or account setting, opened before the change and merged once it is verified. For any other change, replace this paragraph and the list with only the one line "Not a production change", with nothing else in the section, and give the reasons in **Summary**; any other text here counts as a production change, which only the operator merges. <!-- PENDING brief 288 (the operator's answer) -->

- **Type:** <!-- standard (name the catalog entry), normal or emergency (link the incident thread) -->
- **Risk:** <!-- low, medium or high, and why; high: can take the site down or lose data, changes a security control, touches Talos, etcd, Cilium, Argo CD, storage or the databases, or cannot be undone -->
- **Impact:** <!-- what could break, in this repo and in the code repos that use the shared files, and the effect on security and privacy -->
- **Tested:** <!-- the required checks; for medium and high risk, also a run in a code repo's pull request or by hand -->
- **Rollback:** <!-- how it is undone and about how long that takes -->
- **Window:** <!-- high risk: the maintenance window, in New York time; otherwise "when merged" -->
- **Verified:** <!-- after the merge, add a comment saying what showed the change worked, or that it was rolled back -->

## Checklist

Tick each item, or leave it empty and say why under it.

- [ ] **Related documents updated:** other documents the change makes outdated, and the setup guides for anything set by hand
- [ ] **Decisions recorded,** or none made: in the plan's [decision log](https://docs.russetleaf.dev/phase-1-russetleaf-dev/plan/#decision-log), and significant ones as ADRs
- [ ] **Security governance updated,** or none affected: the [statement of applicability](https://docs.russetleaf.dev/security/controls-matrix/) for a control implemented, changed or removed, the [threat model](https://docs.russetleaf.dev/security/threat-model/) for a trust boundary, the [cryptography inventory](https://docs.russetleaf.dev/security/cryptography/) for a use of cryptography, and the [risk register](https://docs.russetleaf.dev/security/risk-register/) or [supplier register](https://docs.russetleaf.dev/security/suppliers/) for a new risk or supplier
- [ ] **Deferred work recorded,** or none: in the phase's [improvements list](https://docs.russetleaf.dev/phase-1-russetleaf-dev/improvements/)
- [ ] **Checks pass locally:** `pre-commit run --all-files`, `bats -r scripts`, `zensical build --strict` and markdownlint
