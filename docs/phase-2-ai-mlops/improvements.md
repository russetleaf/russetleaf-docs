# Phase 2 improvements

Every piece of Phase 2 work that was deliberately put off, in one place: what it is, why it waited, what should trigger it, and what became of it. Whenever a change defers something (a cheaper option chosen for now, a feature left for later, a tool not yet tested), the same change adds it here. The list is kept as the [Phase 1 improvements list](../phase-1-russetleaf-dev/improvements.md) is ("How the list is kept" there), with IDs `I2-<n>`; it is reviewed quarterly and its **Deferred** rows at every weekly review.

## The list

| ID | Kind | Item | Why it was put off | Trigger | Due | Est. hours | Status |
|---|---|---|---|---|---|---|---|
| I2-1 | Deferred | **The local model's column of step 4.1's first evaluation report** ([step 4.1 spec](../specs/phase-2/4.1-evaluation-set.md)): the runner run against `summarizer-local` and the report committed | The plan builds step 4.1 (Core) before steps 3.1 and 3.2 (Extended), which serve the local model, while step 4.1's **Test** compares all three models | Step 3.1 serving the model and step 3.2's `summarizer-local` group in the gateway | [Step 3.2](plan.md#step-32-gateway-routing-to-the-local-model), before its canary is turned on; does not block go-live | 0.5 | Open |
| I2-2 | Improvement | **A stronger judge model for the evaluation gate** than Claude Haiku, which judges its own summaries in step 4.1 ([step 4.1 spec](../specs/phase-2/4.1-evaluation-set.md)) | A stronger model would widen the gateway's Bedrock permissions (a credential change, which is the operator's), and the reference notes and the listed unsupported claims limit the self-preference for now | The judge's scores disagree with the rule results or a reviewer's reading on several posts; or by the first quarterly review | — | 1–2 (plus the credential change) | Open |
