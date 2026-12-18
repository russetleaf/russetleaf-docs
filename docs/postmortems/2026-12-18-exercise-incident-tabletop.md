# Exercise: incident tabletop, one node down, 2026-12-18

- **Type:** tabletop
- **Runbook or guide:** [`incident-response.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/incident-response.md), then [`CiliumAgentNotReady.md`](https://github.com/russetleaf/russetleaf-gitops/blob/main/docs/runbooks/CiliumAgentNotReady.md)
- **Scenario or environment:** step 4.4's acceptance test 6, on `rl-onprem` without touching it: `rl-onprem-cp02` loses power, so `KubeNodeNotReady` and `CiliumAgentNotReady` fire for it, etcd runs on two of its three members, and the site still loads. The operator declared a SEV2 in `#rl-critical` and recorded each stage of the runbook in the declaration's thread, with the time.

## Objectives and results

| Objective | Success criterion | Result (met, partly met, not met) |
|---|---|---|
| The severity and the declaration work for a node failure | A SEV2 declared as a new message in `#rl-critical`, in the runbook's format | Met |
| The thread can serve as a postmortem's timeline | The declaration, one reply per stage (stabilize, preserve evidence, recover, hand off) and the close, each with its time, readable on their own | Met |
| The runbook's order of work and hand-offs hold for an incident that cannot be drilled | Each stage's decision written down: no change needed to stabilize, not a security incident, recovery checks, postmortem due | Partly met: the replies were written for the operator in advance, so the stages were followed rather than decided |

## Timeline

New York time.

| Time | Step | Outcome |
|---|---|---|
| 13:49 | Declare | `[TABLETOP] SEV2 declared` posted in `#rl-critical` |
| 13:51 | Stabilize | The site loads from outside; the other two nodes carry the workloads; no change made |
| 13:52 | Preserve evidence | Not a security incident; the alerts and the node's logs kept |
| 13:53 | Recover | The node powered back on (simulated); the recovery checks listed: three nodes `Ready`, etcd's three members, the Cilium agent, the alerts resolved, the site from outside |
| 13:55 | Hand off | No other runbook applies; a postmortem due within a week (not written for a tabletop) |
| 13:55 | Close | `Resolved` posted in the thread |

## Strengths

- The runbook's message formats and order of work made a thread that tells the incident in order, with times, without editing.
- Slack's thread kept the stages together under the declaration, as the runbook intends.

## Areas for improvement

- **The tabletop was not planned ahead.** It ran on the day of the rollout as an acceptance test, without the exercise program's planning step: no success criteria set days before, and no **injects**. Effect: it tested the thread's mechanics more than the operator's judgment at each stage.
- **The stage replies were written by the coding agent** and pasted by the operator, and the first hand-off of the tabletop gave example text instead of exact steps; the operator asked for exact steps. Effect: the replies show what the runbook expects, not what the operator would have found or decided.
- **No gaps found in the runbook itself:** each stage had what it needed.

## Improvement plan

| Action | Where it is done or tracked | By |
|---|---|---|
| Plan the next incident tabletop a few days ahead, with success criteria and two or three injects (for example, the node does not come back after a power cycle; a second node's Cilium agent restarts) | The [exercise program](../exercises.md)'s calendar: the incident tabletop in March 2027 | The operator |
| In that tabletop, the coding agent acts as facilitator, presenting the scenario and each inject one at a time, and the operator writes every thread message from what they decide | The same exercise's plan | The operator and the coding agent |

## Changes made

None to the runbook. The step 4.4 spec records the result (`russetleaf-docs` #169).
