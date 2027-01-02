# Budget and spending

What the project's budgets are, what of its spending is published and why, and where the private record of every purchase is kept. The monthly figures are on the [spending](spending.md) page.

## The budgets

The project has two budgets, each with its own monthly ceiling, set in [ADR 1072](../phase-1-russetleaf-dev/adr/1072-project-budgets.md):

- **Operating:** what keeps the delivered systems running, secure, backed up and maintained (AWS, GitHub Team, Google Workspace, the domain and the rest); $85 a month during the build, and $130 a month after it, when the AI tools kept for maintenance move to it.
- **Development:** what exists because the build is going on (the Claude plan sized for the build, and the OpenAI API that `rl-cross-review` calls with its own key, billed by use under a hard spend limit within the budget's $40 line for AI suppliers, the amount pending the operator's decision 22 on [pull request #1175](https://github.com/russetleaf/russetleaf-docs/pull/1175)); $240 a month, closed when the last planned phase closes, by the decision recorded at its review rather than on a fixed date.

One-time purchases, such as hardware, are decided in their own money brief and sit outside both monthly ceilings. The operator reviews both budgets on the first working day of each month, in the plan's [recurring tasks during the build](../phase-1-russetleaf-dev/plan.md#recurring-tasks-during-the-build).

## What is published and why

The operator decided on 2027-01-01 to publish **monthly totals, with the per-purchase ledger kept private** ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2027-01-01). The [spending](spending.md) page shows:

- recurring costs as one total per supplier a month;
- one-time purchases as one total per budget a month, with no supplier, item or date;
- each month against the ceilings, the current month and a forecast to the end of the build and after it;
- every figure rounded to the whole dollar, and no date finer than a month.

The dates of purchases and renewals, the plan held with each supplier and the exact amounts paid stay private. NIST SP 800-53 Rev. 5, AC-22, asks that content be reviewed "to ensure that nonpublic information is not included" before it is posted, and MITRE ATT&CK names "times/dates of purchases and shipments" and "purchase invoices" as material an attacker gathers before an attack (T1591.003, T1592.001), with the advice that "Efforts should focus on minimizing the amount and sensitivity of data available to external parties" (M1056). The generator builds that review in: it checks each page before writing it, and refuses to write one that holds a date finer than a month or a figure with cents; items, and the suppliers of one-time purchases, never reach the page. Exact amounts with tax would also let a reader work out the sales-tax rate. The suppliers and the estimated costs are already public in the [supplier register](../security/suppliers.md) and the [overview](../overview.md), so the monthly totals add little beyond a public check of those estimates against real spending.

## Where the ledger lives

The ledger is **Internal** ([security policy](../security/policy.md#information-classification), "spending records and receipts"):

- **The source:** a Google Sheet in the operator's Google Workspace Drive, one row per bill or purchase, each amount in whole dollars; it is named `rl-spending-ledger` by the [naming standard](../standards/naming.md#google-workspace)'s rule for Drive files the project keeps.
- **The export:** a CSV copy at `~/.local/share/russetleaf/finance/ledger.csv` on the workstation, in a folder only the operator's user can read, outside every repository; `tools/finance_report.py` reads it and refuses to run on a ledger inside a Git repository.
- **The receipts:** in the operator's Workspace mail and Drive.

The [spending ledger setup guide](../phase-1-russetleaf-dev/setup/spending-ledger.md) creates the sheet, exports it and runs the generator, and gives the monthly steps.

## References

- MITRE: ["Gather Victim Host Information: Hardware"](https://attack.mitre.org/techniques/T1592/001/) (T1592.001), checked 2027-01-01
- MITRE: ["Gather Victim Org Information"](https://attack.mitre.org/techniques/T1591/) (T1591, mitigation M1056), checked 2027-01-01
- MITRE: ["Gather Victim Org Information: Identify Business Tempo"](https://attack.mitre.org/techniques/T1591/003/) (T1591.003), checked 2027-01-01
- NIST: ["AC-22: Publicly Accessible Content"](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-22/) (SP 800-53 Rev. 5, through csf.tools), checked 2027-01-01
