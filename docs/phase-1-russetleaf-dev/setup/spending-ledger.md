# Setup guide: the spending ledger and the public spending page

The step-by-step procedure for the project's **spending ledger**, the private record of every bill and purchase, and the public [spending](../../finance/spending.md) page generated from it: the Google Sheet `rl-spending-ledger` in the operator's Google Workspace Drive, its CSV export on the workstation at `~/.local/share/russetleaf/finance/ledger.csv`, and the generator `tools/finance_report.py`. Part 1 is done once; Part 2 is done each month, in the monthly budget review on the first working day (the plan's [recurring tasks during the build](../plan.md#recurring-tasks-during-the-build)). What is published and why is on the [budget and spending](../../finance/index.md) page; the budgets and their ceilings are in [ADR 1072](../adr/1072-project-budgets.md).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> The ledger is **Internal** ([security policy](../../security/policy.md#information-classification), "spending records and receipts"): it stays in the operator's Workspace Drive and in the workstation's folder above, and is never committed, pasted into a chat or an issue, or shown to a coding agent. Only the generated page is published. The generator refuses to read a ledger inside a Git repository, and the repository's `.gitignore` ignores any `*ledger*.csv`.

## Before starting

Have these ready:

- **The Firefox profile `russetleaf`,** signed in to the operator's daily Workspace account, `<name>@russetleaf.dev`, with a security key ([workstation install guide, Part 7](workstation-install.md#part-7-two-firefox-profiles); [Google Workspace setup guide](google-workspace.md)).
- **The clone** `~/GitHub/russetleaf-docs`, on `main`, with `tools/finance_report.py` merged.
- **The bills and receipts** to enter: the suppliers' emails in the Workspace mailbox, and the receipts for one-time purchases.

### The ledger's columns

One row per bill or purchase, under a header row with these six columns, in this order:

| Column | What it holds | Example |
|---|---|---|
| `date` | The day of the bill or purchase, formatted `yyyy-mm-dd` (Part 1, step 3) | `2027-01-04` |
| `supplier` | The supplier, as the [supplier register](../../security/suppliers.md) writes it | `GitHub` |
| `item` | What was bought; private, never published | `Team plan` |
| `kind` | `recurring` for a monthly bill, `yearly` for a yearly charge (the domain's renewal), `one-time` for a purchase such as hardware | `recurring` |
| `budget` | `operating` or `development`, as [ADR 1072](../adr/1072-project-budgets.md)'s "What belongs where" table classes the cost | `operating` |
| `amount` | Dollars (USD) with tax, rounded to the whole dollar ($130 for $129.38); cents are accepted too | `130` |

Never enter an order number, card digits, an address or a serial number: the ledger needs none of them. A refund or credit is a row with a negative amount.

## Part 1: Create the ledger (once)

Google's pages: ["How to use Google Sheets"](https://support.google.com/docs/answer/6000292?hl=en&co=GENIE.Platform%3DDesktop), ["Format numbers in a spreadsheet"](https://support.google.com/docs/answer/56470?hl=en&co=GENIE.Platform%3DDesktop) and ["Create, view, or download a file"](https://support.google.com/docs/answer/49114?hl=en&co=GENIE.Platform%3DDesktop).

1. **Check that no ledger exists yet,** in the Firefox profile `russetleaf`: open [https://drive.google.com/drive/my-drive](https://drive.google.com/drive/my-drive) and type `rl-spending-ledger` in the search bar at the top of the page (Google's page names it the "Search bar"), then press Enter. Expected: the account picture at the top right is the Workspace account, and no file is found. If a file named `rl-spending-ledger` is found, the ledger exists: skip to step 5.
2. **Create the spreadsheet:** open [https://sheets.google.com/create](https://sheets.google.com/create). Google: "You can also go directly to sheets.google.com/create", which creates a new spreadsheet in the signed-in account's Drive. Expected: a blank spreadsheet opens, titled **Untitled spreadsheet** at the top left, with one tab, **Sheet1**, at the bottom.
3. **Name it and lay out its columns:**
    1. Select the title **Untitled spreadsheet** at the top left, type `rl-spending-ledger` and press Enter (**Not documented:** Google's pages read for this guide do not describe renaming from the title; the title is a text box on the screen). The name follows the [naming standard](../../standards/naming.md)'s general rules: the short code, no site, since the ledger serves the whole project.
    2. In row 1, type the six column names, one a cell from **A1** to **F1**: `date`, `supplier`, `item`, `kind`, `budget`, `amount`.
    3. **Format the date column** so its dates export as `yyyy-mm-dd` whatever the spreadsheet's locale: select column **A** by its letter, then **Format → Number → Custom number format**; Google: "Click **Custom number format**." and "You can also add your own custom number format into the text box.", then "Click **Apply**.". Type `yyyy-mm-dd` in the text box and select **Apply**. The tokens are Google's: `yyyy` is the "4-digit year", `dd` the "Day of the month, with a leading 0", and `mm` the month, since the token next to it is not an hour or a second ([Date and number formats](https://developers.google.com/workspace/sheets/api/guides/formats)). A CSV export holds what the cells show, so a date shown as `1/4/2027` would reach the generator in that form, and the generator refuses it.
    4. Leave the other columns in the **Automatic** format: an amount typed as `130` exports as `130`, and one formatted as currency (`$130.00`) is accepted too.

    Expected: the title reads `rl-spending-ledger`; row 1 holds the six names; typing `2027-01-04` in **A2** shows `2027-01-04` (delete it again before going on).
4. **Enter the history:** one row per bill or purchase since the project started, by the [ledger's columns](#the-ledgers-columns), from the bills and receipts in the Workspace mailbox. Expected: every row has all six cells filled, each `kind` is `recurring`, `yearly` or `one-time`, and each `budget` is `operating` or `development`.
5. **Create the export folder** on the workstation, readable by the operator's user only:

    ```bash
    install -d -m 700 ~/.local/share/russetleaf/finance
    ls -ld ~/.local/share/russetleaf/finance
    ```

    Expected: one line starting `drwx------`, with the operator's user as owner, ending `/finance`. A folder that existed with other permissions: run `chmod 700 ~/.local/share/russetleaf/finance` and check again.
6. **Publish the first page:** go on to Part 2 from step 2, which exports the ledger, runs the generator and publishes the page.

## Part 2: Each month, in the budget review

On the first working day of each month, when `rl-reminder-budget-review` shows, as the first part of the monthly budget review.

1. **Add the month's rows:** in the Firefox profile `russetleaf`, open [https://drive.google.com/drive/my-drive](https://drive.google.com/drive/my-drive), search for `rl-spending-ledger` and open it. Add one row for each bill received and each purchase made since the last review, from the suppliers' emails (the AWS bill, Anthropic, GitHub, Google Workspace, OpenAI, the domain's renewal in its month, and any other supplier in the [supplier register](../../security/suppliers.md)). Expected: the last rows hold the month's bills, each `date` shown as `yyyy-mm-dd`, the amounts in whole dollars.
2. **Download the CSV:** with the spreadsheet open and the tab **Sheet1** selected, **File → Download**, then the comma-separated values item; Google: "At the top, click **File** and then **Download**." and "Choose a file type. The file will download onto your computer." (**Not documented:** Google's page does not name the CSV item; look for the one ending `(.csv)`. A CSV holds one tab, so the ledger keeps to one.) Expected: Firefox shows one finished download whose name starts `rl-spending-ledger` and ends `.csv`, in `~/Downloads`.
3. **Move it into the export folder,** replacing last month's copy, and leave no copy in `~/Downloads`:

    ```bash
    ls -1 ~/Downloads/rl-spending-ledger*.csv
    ```

    Expected: exactly one line. More than one: delete the older ones in the Files app, or with `rm` on their exact names, and run the line again. Then:

    ```bash
    install -m 600 ~/Downloads/rl-spending-ledger*.csv ~/.local/share/russetleaf/finance/ledger.csv
    rm ~/Downloads/rl-spending-ledger*.csv
    ls -l ~/.local/share/russetleaf/finance/ledger.csv
    head -n 1 ~/.local/share/russetleaf/finance/ledger.csv
    ```

    Expected: `ls` shows `-rw-------` and the operator's user; `head` prints the header row alone, `date,supplier,item,kind,budget,amount`.
4. **Start the branch for the month's page,** in the clone, with the month in the branch name (`pm-spending-2027-01` for January 2027, by the [naming standard](../../standards/naming.md)'s branch rule):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git status --short
    git switch main
    git pull --ff-only
    git switch -c "pm-spending-$(TZ=America/New_York date +%Y-%m)"
    ```

    Expected: `git status --short` prints nothing (anything listed is work in progress from another session: stop and commit or stash it first); `git pull --ff-only` asks for a touch of a YubiKey for the SSH key, then prints `Already up to date.` or the files it updated; the last line prints `Switched to a new branch 'pm-spending-<yyyy-mm>'`.
5. **Run the generator:**

    ```bash
    cd ~/GitHub/russetleaf-docs
    python3 tools/finance_report.py
    git diff --stat
    ```

    Expected: `latest row in the ledger: <yyyy-mm-dd>`, the date of the newest row, which is in the past month or this one (an older date means a bill is missing or the export is last month's: go back to step 1), then a `wrote` line naming the [spending](../../finance/spending.md) page's file; `git diff --stat` lists that one file, `spending.md`, with its path. An error such as `invalid ledger ...: row 7: date is not YYYY-MM-DD` names the row to fix in the sheet: fix it, then repeat from step 2. `refused: the ledger ... is inside the Git repository` means the file is in the wrong place: repeat step 3.
6. **Review the page before it is published** (AC-22's review of content before posting): open the generated page in `vim`, read it, and quit with `:q`:

    ```bash
    cd ~/GitHub/russetleaf-docs
    vim docs/finance/spending.md
    ```

    Check each budget's line for the month against its ceiling: a figure marked **over the ceiling** is a finding for the budget review ([ADR 1072](../adr/1072-project-budgets.md), "When to revisit"). Expected: no item, no day of the month and no cents anywhere on the page; each recurring supplier on the page is one the [supplier register](../../security/suppliers.md) lists.
7. **Commit and push:**

    ```bash
    cd ~/GitHub/russetleaf-docs
    git add docs/finance/spending.md
    git diff --cached --stat
    git commit -S -m "Spending: the page for $(TZ=America/New_York date '+%B %Y')"
    git push -u origin "$(git branch --show-current)"
    ```

    Expected: `git diff --cached --stat` lists the one file `spending.md`, with its path; the commit asks for a touch of a YubiKey for the signing key; the push asks for a touch of a YubiKey for the SSH key, then prints a line with `[new branch]` and the branch name.
8. **Open and merge the pull request:** open `https://github.com/russetleaf/russetleaf-docs/compare/main...pm-spending-<yyyy-mm>?quick_pull=1`, with the branch's own month in place of `<yyyy-mm>`. In the **Change** section of the body, write the line `Not a production change`, then select **Create pull request**. Once every check shows a green tick, select **Squash and merge**, then **Confirm squash and merge**. Expected: the pull request shows **Merged**, and the [spending](../../finance/spending.md) page on the docs site shows the month a few minutes later.
9. **Return the clone to `main`:**

    ```bash
    cd ~/GitHub/russetleaf-docs
    git switch main
    git pull --ff-only
    ```

    Expected: `Switched to branch 'main'`, then the pull lists `spending.md`, with its path, among the files updated, after a touch of a YubiKey.

The rest of the budget review (the AWS figures, each supplier's bill against the design's cost tables, and the review recorded as done) follows the plan's [recurring tasks during the build](../plan.md#recurring-tasks-during-the-build).

## Checks

- [ ] `rl-spending-ledger` is in the Workspace account's Drive, with the six columns in row 1 and column **A** formatted `yyyy-mm-dd` (Part 1, step 3).
- [ ] `~/.local/share/russetleaf/finance` is `drwx------` and `ledger.csv` in it `-rw-------`, and no `rl-spending-ledger*.csv` is left in `~/Downloads` (Part 1, step 5; Part 2, step 3).
- [ ] `python3 tools/finance_report.py` prints a latest row in the past month or this one (Part 2, step 5).
- [ ] The published page holds no item, no day of the month and no cents, and each month over a ceiling is marked (Part 2, step 6).

## If something goes wrong

- **The generator says `no ledger at ...`:** the export was not moved; repeat Part 2, step 3.
- **Dates export as `1/4/2027` or a number:** column **A** lost its format, or rows were pasted from elsewhere with their own format; repeat Part 1, step 3.3, on the whole column, then Part 2 from step 2.
- **A supplier's name is refused** (`supplier holds a character the page cannot show`): write it without `|`, `<`, `>`, `[`, `]`, `` ` ``, `*`, `_` or `\`, as the supplier register writes it.
- **The ledger was committed or pasted somewhere public by mistake:** treat it as a leak of Internal information: remove it, and tell the agent so the risk is recorded; Git history and the GitLab mirrors keep a committed file after it is deleted.

## References

- Google: ["Create, view, or download a file"](https://support.google.com/docs/answer/49114?hl=en&co=GENIE.Platform%3DDesktop) (**File → Download**), checked 2027-01-01
- Google: ["Date and number formats"](https://developers.google.com/workspace/sheets/api/guides/formats) (the `yyyy`, `mm` and `dd` tokens), checked 2027-01-01
- Google: ["Format numbers in a spreadsheet"](https://support.google.com/docs/answer/56470?hl=en&co=GENIE.Platform%3DDesktop) (**Format → Number → Custom number format**), checked 2027-01-01
- Google: ["How to use Google Drive"](https://support.google.com/drive/answer/2424384?hl=en&co=GENIE.Platform%3DDesktop) (the Drive home page), checked 2027-01-01
- Google: ["How to use Google Sheets"](https://support.google.com/docs/answer/6000292?hl=en&co=GENIE.Platform%3DDesktop) (`sheets.google.com/create`), checked 2027-01-01
