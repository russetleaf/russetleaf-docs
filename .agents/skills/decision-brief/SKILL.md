---
name: decision-brief
description: Use whenever putting a decision to the operator, in a chat reply, a spec's Decisions section or a ready brief in the scratch folder. Gives the fixed skeleton of a decision brief, from "Decision N of M" to the Recommendation heading with its Why and Why not the others parts, and a filled-in example.
---

# Decision brief template

A decision brief puts one decision to the operator. The form and its rules are in [`AGENTS.md`, "Decision briefs"](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md#decision-briefs), under "Ask the operator first"; this skill gives the exact skeleton to fill in, so the recommendation is never left in a closing paragraph. For Claude Code, the Stop hook (`tools/claude_open_items_hook.py`) sends back a reply whose brief lacks a part of it; its docstring says exactly what it checks.

## Rules for filling it in

1. **One decision per brief, one brief per reply,** in the order the work needs them.
2. **The parts come in the skeleton's order,** with the labels written as shown, in bold, so the operator and the hook find each one.
3. **The standard part holds passages quoted word for word, each with its URL, read in this session (by the agent or the verifier),** from the industry and security standards that apply, alongside the vendor's own documentation, and how comparable production systems handle the question (`AGENTS.md`, "Decision briefs"). A vendor's product documentation alone is not enough when an industry standard covers the question. "Common practice", "usually" or a claim from memory is never a standard.
4. **Each option starts its own line** with its letter and a colon (`- **A: <short name>.**`), so the option letters can be found.
5. **The recommendation is a heading line of its own,** `Recommendation: <letter>, <short name>`, naming one option only, never a sentence inside a paragraph.
6. **Every Why bullet rests on a quoted standard or a stated fact** from the brief: name the standard or the fact in the bullet.
7. **Why not the others has one line per option not chosen,** each starting with that option's letter.
8. **What changed** appears only when a brief is put again after a fact behind it changed, just before the Recommendation; it says which fact changed and whether the recommendation moved.

## Skeleton

```text
**Decision N of M: <title>**

**The problem:** <what is being built, and why a choice is needed>

**The standard:**

- <Standard name>, <section>: "<passage quoted word for word>" (<URL>)
- <Vendor documentation>: "<passage quoted word for word>" (<URL>)
- Comparable production systems: <how they handle the question, with a source>
- <or: No industry standard found; sources searched: <list>. No vendor guidance found; pages searched: <list>.>

**Options:**

- **A: <short name>.** Builds: <what gets built>. Cost: <hours>, <money>. Risk: <risk>. Leaves: <work left for later>. Departure: <the standard, plan or ADR departed from, or "none">.
- **B: <short name>.** Builds: ... Cost: ... Risk: ... Leaves: ... Departure: ...
- **C: <short name>.** Builds: ... Cost: ... Risk: ... Leaves: ... Departure: ...

**What changed:** <only when the brief is put again: the fact that changed, and whether the recommendation moved>

### Recommendation: <letter>, <short name>

**Why:**

- <reason, tied to the quoted standard or a stated fact>
- <reason>

**Why not the others:**

- **<letter>, <short name>:** <one line>
- **<letter>, <short name>:** <one line>
```

## Example

The example shows the form only, and its sources are illustrative: the Argo CD passage was read on 2027-01-01, but the other sources were not searched for a real decision.

```text
**Decision 1 of 1: Argo CD sync mode for CoreDNS**

**The problem:** The CoreDNS configuration is deployed by Argo CD. A bad change breaks name resolution for the whole cluster, so the sync mode decides whether a merged commit applies itself.

**The standard:**

- Argo CD, Automated Sync Policy, "Automated Sync Semantics": "Automatic sync will not reattempt a sync if the previous sync attempt against the same commit-SHA and parameters had failed." (https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- No industry standard found; sources searched: NIST SP 800-53 Rev. 5 (the CM family), the CIS Kubernetes Benchmark.
- Comparable production systems: Argo CD sets the sync policy per application, so each team chooses per component.

**Options:**

- **A: Manual sync.** Builds: the application with no automated policy. Cost: 0.5 hours, no money. Risk: a merged fix waits for the operator. Leaves: nothing. Departure: none.
- **B: Automatic sync with self-heal.** Builds: the application with automated sync and self-heal. Cost: 0.5 hours, no money. Risk: a bad commit applies itself within minutes. Leaves: a rollback runbook. Departure: none.

### Recommendation: A, Manual sync

**Why:**

- A bad commit never applies itself, and name resolution is a single point of failure for every workload.
- The quoted page says automatic sync does not reattempt a commit whose sync failed, so under B a failed CoreDNS change still waits for the operator, and B saves no step in the case that matters most.

**Why not the others:**

- **B, Automatic sync with self-heal:** saves one click per change at the price of an unattended cluster-wide outage.
```
