# Setup guide: the spending ledger and the public spending page

The step-by-step procedure for the project's **spending ledger**, the private record of every bill and purchase, and the public [spending](../../finance/spending.md) page generated from it: the Google Sheet `rl-spending-ledger` in the operator's Google Workspace Drive (named by the [naming standard](../../standards/naming.md#google-workspace)'s rule for Drive files the project keeps), its CSV export on the workstation at `~/.local/share/russetleaf/finance/ledger.csv`, and the generator `tools/finance_report.py`. Part 1 is done once; Part 2 is done each month, in the monthly budget review on the first working day (the plan's [recurring tasks during the build](../plan.md#recurring-tasks-during-the-build)). What is published and why is on the [budget and spending](../../finance/index.md) page; the budgets and their ceilings are in [ADR 1072](../adr/1072-project-budgets.md).

> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.

> [!IMPORTANT]
> The ledger is **Internal** ([security policy](../../security/policy.md#information-classification), "spending records and receipts"): it stays in the operator's Workspace Drive and in the workstation's folder above, and is never committed, or pasted into a chat or an issue (the security policy's acceptable use: no "private detail is pasted into an AI tool, a chat, an issue or a public repository"). Only the generated page is published. The generator refuses to read a ledger inside a Git repository, and the repository's `.gitignore` ignores any `*ledger*.csv`.

## Before starting

Have these ready:

- **The Firefox profile `russetleaf`,** signed in to the operator's daily Workspace account, `<name>@russetleaf.dev` ([workstation install guide, Part 7](workstation-install.md#part-7-two-firefox-profiles); [Google Workspace setup guide](google-workspace.md)). To check, or to sign in: in that profile, open [https://myaccount.google.com](https://myaccount.google.com). If Google asks to sign in, it asks first for the email, `<name>@russetleaf.dev`. The YubiKeys are registered as passkeys, and Google: "By default, when you create a passkey, you opt in to a passkey-first, password-less sign-in experience.", so it then asks either for the security key alone (the YubiKey's FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, then a touch; **Try another way** leads to the password), or for the password, from the Bitwarden item `Google Workspace russetleaf - operator login`, and then a touch of the YubiKey (and its FIDO2 PIN, from the same `YubiKeys - PINs` item, if the browser asks for it). The account is in Advanced Protection, which "requires security keys or passkeys for sign in", so it never asks for a code. Expected: the Google Account page opens; select the account picture at the top right, and the menu shows `<name>@russetleaf.dev` (**Not documented:** Google's pages do not describe this page after sign-in; recorded from the screen).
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
| `amount` | Dollars (USD) with tax, rounded to the whole dollar ($130 for $129.38), since the ledger keeps whole dollars; the generator accepts cents and rounds them, should a row hold them | `130` |

Never enter an order number, card digits, an address or a serial number: the ledger needs none of them. A refund or credit is a row with a negative amount.

## Part 1: Create the ledger (once)

Google's pages: ["How to use Google Drive"](https://support.google.com/drive/answer/2424384?hl=en&co=GENIE.Platform%3DDesktop), ["Search for files in Google Drive"](https://support.google.com/drive/answer/2375114?hl=en&co=GENIE.Platform%3DDesktop), ["How to use Google Sheets"](https://support.google.com/docs/answer/6000292?hl=en&co=GENIE.Platform%3DDesktop), ["Format numbers in a spreadsheet"](https://support.google.com/docs/answer/56470?hl=en&co=GENIE.Platform%3DDesktop) and ["Create, view, or download a file"](https://support.google.com/docs/answer/49114?hl=en&co=GENIE.Platform%3DDesktop).

1. **Check that no ledger exists yet,** in the Firefox profile `russetleaf`: open [https://drive.google.com/drive/my-drive](https://drive.google.com/drive/my-drive) and type `rl-spending-ledger` in the search bar at the top of the page (Google: "Use the “Search bar” and “Filter chips” to find suggested files by:"), then press Enter (Google: "To get more results, hit "Enter.""). Expected: the account picture at the top right is the Workspace account, `<name>@russetleaf.dev`, and no file is found (**Not documented:** Google's pages do not describe the screen for a search with no result). If a file named `rl-spending-ledger` is found, the ledger exists: skip to step 5.
2. **Create the spreadsheet:** open [https://sheets.google.com/create](https://sheets.google.com/create). Google: "You can also create new spreadsheets from the URL sheets.google.com/create.". The spreadsheet is created in the Drive of the account signed in, so check the account picture at the top right first. Expected: the account picture is the Workspace account, `<name>@russetleaf.dev` (another account: close the tab, switch to the Workspace account from the picture and open the address again); a blank spreadsheet opens, titled **Untitled spreadsheet** at the top left, with one tab, **Sheet1**, at the bottom (**Not documented:** these two labels are not on Google's pages; they are what the screen is expected to show).
3. **Name it and lay out its columns:**
    1. Rename it; Google ("Rename a file"): "Click the name at the top of the file.", "Type a new name." and "Press **Enter**.". Click **Untitled spreadsheet**, type `rl-spending-ledger` and press Enter. Sheets saves every change by itself, with no save button.
    2. In row 1, type the six column names, one a cell from **A1** to **F1**: `date`, `supplier`, `item`, `kind`, `budget`, `amount`.
    3. **Format the date column** so its dates export as `yyyy-mm-dd` whatever the spreadsheet's locale: select column **A** by its letter, then **Format → Number → Custom date and time**; Google: "Highlight the data you want to format.", "Click **Format** > **Number**.", "Click **Custom date and time**.", "Search in the menu text box to select a format. You can also add your own custom date or time format into the text box." and "Click **Apply**.". Type `yyyy-mm-dd` in the text box and select **Apply**. Expected: the dialog closes, and any date in column **A** shows in the chosen format, `yyyy-mm-dd`. The tokens are Google's: `yyyy` is the "4-digit year", `dd` the "Day of the month, with a leading 0", and `mm` the month, since the token next to it is not an hour or a second ([Date and number formats](https://developers.google.com/workspace/sheets/api/guides/formats)). **Not documented:** Google's help pages do not say whether a CSV download holds the values as the cells show them or as stored; the format makes both the same, and the generator refuses a date in any other form, naming its row, so the first run is the check.
    4. Leave the other columns in the **Automatic** format: an amount typed as `130` exports as `130`, and one formatted as currency (`$130.00`) is accepted too.

    Expected: the title reads `rl-spending-ledger`; row 1 holds the six names; typing `1/4/2027` in **A2** shows `2027-01-04` (delete it again before going on; a cell that still shows `1/4/2027` means the format was not applied: repeat step 3.3).
4. **Enter the history:** one row per bill or purchase since the project started, by the [ledger's columns](#the-ledgers-columns), from the bills and receipts in the Workspace mailbox. Expected: every row has all six cells filled, each `kind` is `recurring`, `yearly` or `one-time`, and each `budget` is `operating` or `development`.
5. **Create the export folder** on the workstation, readable by the operator's user only:

    ```bash
    install -d -m 700 ~/.local/share/russetleaf/finance
    ls -ld ~/.local/share/russetleaf/finance
    ```

    Expected: one line starting `drwx------`, with the operator's user as owner, ending `/finance`; `install -d -m 700` also sets the mode of a folder that already existed.
6. **Publish the first page:** go on to Part 2 from step 2, which exports the ledger, runs the generator and publishes the page. Expected: at the end of Part 2, the [spending](../../finance/spending.md) page has no "No spending is recorded yet" line; it shows a **Latest bill or purchase in the ledger:** line naming the month of the newest row, and its **By month** and **Recurring costs by supplier** tables go back to the month of the earliest row entered in step 4, as monthly totals only.

## Part 2: Each month, in the budget review

On the first working day of each month, when `rl-reminder-budget-review` shows, as the first part of the monthly budget review.

1. **Add the month's rows:** in the Firefox profile `russetleaf`, open [https://drive.google.com/drive/my-drive](https://drive.google.com/drive/my-drive), check that the account picture at the top right is the Workspace account, `<name>@russetleaf.dev`, type `rl-spending-ledger` in the search bar at the top of the page, press Enter, and open the file found. Add one row for each bill received and each purchase made since the last review, from the suppliers' emails (the AWS bill, Anthropic, GitHub, Google Workspace, OpenAI, the domain's renewal in its month, and any other supplier in the [supplier register](../../security/suppliers.md)). Sheets saves each change by itself. Expected: the last rows hold the month's bills, each `date` shown as `yyyy-mm-dd`, the amounts in whole dollars.
2. **Download the CSV:** with the spreadsheet open and the tab **Sheet1** selected, **File → Download**, then the comma-separated values item; Google: "At the top, click **File** and then **Download**." and "Choose a file type. The file will download onto your computer." (**Not documented:** Google's help pages do not name the CSV item, look for the one with `.csv` in it; nor say which tab a CSV download holds, or how the file is named. Google's Drive API reference lists its own CSV export as "Comma Separated Values (first-sheet only)", so the ledger keeps to one tab, **Sheet1**, which covers both the first tab and the current one.) If Firefox asks where to save the file, choose `~/Downloads`. Expected: Firefox shows one finished download whose name starts `rl-spending-ledger` and ends `.csv`, in `~/Downloads`; record the labels and the file name the screen showed in this step if they differ.
3. **Move it into the export folder,** replacing last month's copy, and leave no copy in `~/Downloads`:

    ```bash
    ls -1 ~/Downloads/rl-spending-ledger*.csv
    ```

    Expected: exactly one line, the downloaded file. `ls: cannot access` means the download went elsewhere: find it in Firefox's downloads list (the arrow at the top right), and move it to `~/Downloads` with the Files app. More than one line means earlier downloads were left there: delete them all, in a block of its own, then repeat from step 2:

    ```bash
    rm ~/Downloads/rl-spending-ledger*.csv
    ls -1 ~/Downloads/rl-spending-ledger*.csv
    ```

    Expected: `rm` prints nothing, and `ls` then prints `ls: cannot access '/home/<user>/Downloads/rl-spending-ledger*.csv': No such file or directory`.

    With exactly one line, move the file; `install` refuses when more than one file matches, and then nothing is deleted:

    ```bash
    install -m 600 ~/Downloads/rl-spending-ledger*.csv ~/.local/share/russetleaf/finance/ledger.csv && rm ~/Downloads/rl-spending-ledger*.csv
    ls -l ~/.local/share/russetleaf/finance/ledger.csv
    head -n 1 ~/.local/share/russetleaf/finance/ledger.csv
    ```

    Expected: `ls` shows `-rw-------` and the operator's user; `head` prints the header row alone, `date,supplier,item,kind,budget,amount`.
4. **Start the branch for the month's page,** in the clone, with the month in the branch name (`pm-spending-2027-01` for January 2027, by the [naming standard](../../standards/naming.md)'s branch rule):

    1. **Check the clone first** (read-only):

        ```bash
        cd ~/GitHub/russetleaf-docs
        git status --short
        git branch --show-current
        ```

        Expected: `git status --short` prints nothing, and the branch is `main`. Anything listed is work in progress from another session: stop, and have it committed before going on; another branch: run `git switch main` and check again.
    2. **Update `main`,** in a block of its own, since `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

        ```bash
        cd ~/GitHub/russetleaf-docs
        git pull --ff-only
        ```

        Expected: after the touch, `Already up to date.` or the list of files updated.
    3. **Create the branch:**

        ```bash
        cd ~/GitHub/russetleaf-docs
        git switch -c "pm-spending-$(TZ=America/New_York date +%Y-%m)"
        ```

        Expected: `Switched to a new branch 'pm-spending-<yyyy-mm>'`, with this month. `fatal: a branch named ... already exists` means the month's page was started before: run `git switch "pm-spending-$(TZ=America/New_York date +%Y-%m)"` instead, and go on.
5. **Run the generator:**

    ```bash
    cd ~/GitHub/russetleaf-docs
    python3 tools/finance_report.py
    git diff --stat
    ```

    Expected: `latest row in the ledger: <yyyy-mm-dd>`, the date of the newest row, which is in the past month or this one (an older date means a bill is missing or the export is last month's: go back to step 1), then a `wrote` line naming the [spending](../../finance/spending.md) page's file; `git diff --stat` lists that one file, `spending.md`, with its path. An error such as `invalid ledger ...: row 7: date is not YYYY-MM-DD` names the row to fix in the sheet: fix it, then repeat from step 2. `refused: the ledger ... is inside the Git repository ...` means a folder above `~/.local/share/russetleaf/finance/` holds a `.git` (the home folder made into a repository, for example), so the ledger could be committed there: stop, and report it to the agent before going on.
6. **Review the page before it is published** (AC-22's review of content before posting): open the generated page in `vim`, read it, and quit with `:q`:

    ```bash
    cd ~/GitHub/russetleaf-docs
    vim docs/finance/spending.md
    ```

    Check each budget's line for the month against its ceiling: a figure marked **over the ceiling** is a finding for the budget review ([ADR 1072](../adr/1072-project-budgets.md), "When to revisit"). Expected: no item, no day of the month and no cents anywhere on the page; each recurring supplier on the page is one the [supplier register](../../security/suppliers.md) lists.
7. **Stage the page** (read-only check after it):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git add docs/finance/spending.md
    git diff --cached --stat
    ```

    Expected: `git diff --cached --stat` lists the one file `spending.md`, with its path, and nothing else.
8. **Commit,** in a block of its own, since signing asks for a touch of the YubiKey plugged in (the signing key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git commit -S -m "Spending: the page for $(LC_TIME=C TZ=America/New_York date '+%B %Y')"
    ```

    Expected: after the touch, a line naming the branch and the summary `Spending: the page for <Month YYYY>`, then `1 file changed`.
9. **Push,** in a block of its own, since the push asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git push -u origin "$(git branch --show-current)"
    ```

    Expected: after the touch, a line with `[new branch]` and the branch name, and the push ending `set up to track 'origin/pm-spending-<yyyy-mm>'`.
10. **Print the address of the pull request form** (read-only):

    ```bash
    cd ~/GitHub/russetleaf-docs
    br="$(git branch --show-current)"
    [ "${br}" != main ] && echo "https://github.com/russetleaf/russetleaf-docs/compare/main...${br}?quick_pull=1" || echo "on main: stop"
    ```

    Expected: one address, `https://github.com/russetleaf/russetleaf-docs/compare/main...pm-spending-<yyyy-mm>?quick_pull=1` (GitHub: `quick_pull` "Opens the "Open a pull request" page for the compared branches."). `on main: stop` means the branch of step 4 was not created: go back to step 4.
11. **Open the pull request, wait for its checks and merge it,** in the browser ([creating a pull request](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request), [merging a pull request](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request)):
    1. **Open the form:** open the address step 10 printed, signed in on `https://github.com` as the operator's personal GitHub account. If GitHub asks to sign in, it asks for the account's username and password, both from the Bitwarden item `GitHub personal - operator login`, then, after selecting **Use security key**, a touch of the YubiKey (and its FIDO2 PIN, from the Bitwarden item `YubiKeys - PINs`, if the browser asks for it). Expected: the form to open a pull request, with the **base** branch `main` and the **compare** branch `pm-spending-<yyyy-mm>`, a title field, and the description box holding the repository's template.
    2. **Type the title and fill in the body:** in the title field, type `Spending: the page for <Month YYYY>`, the commit's summary line. In the description box, fill in the template's sections in place: **Summary**, the line `The month's public spending page, generated from the private ledger by tools/finance_report.py; documentation only, so not a production change.`; **Links**, `none` for the issue and the spec; **Change**, its paragraph and its list replaced by only the line `Not a production change`, with nothing else in the section; and the **Checklist**, as follows (the month's page changes nothing else, so four items are ticked as "none" and one is left empty with its reason):

        - **Related documents updated:** tick it (`[x]`), with the line `None: the page is generated, and no other document changes with it.` under it.
        - **Decisions recorded:** tick it, with `None made.` under it.
        - **Security governance updated:** tick it, with `None affected: the page holds only monthly totals, checked by the generator.` under it.
        - **Deferred work recorded:** tick it, with `None.` under it.
        - **Checks pass locally:** leave it empty (`[ ]`), with `Only the generator was run; CI runs the checks.` under it.

        Replace every `<!-- ... -->` comment with the text. Expected: the title field holds the title, and the description box the filled sections, with no `<!--` left in it.
    3. **Create it:** click **Create pull request** (GitHub's documentation writes it Create Pull Request), not **Create draft pull request** in the button's drop-down. Expected: the pull request's page opens, at `https://github.com/russetleaf/russetleaf-docs/pull/<n>`, with its checks starting at the bottom of the page.
    4. **Wait for the checks:** scroll down to the bottom of the pull request and watch the list of checks. Expected: within about five minutes every check is listed, then each shows a green check; the `merge-gate` row passes by itself, as the operator's own change from a branch that does not start with `agent/`. If a check fails, nothing is merged: tell the agent, which reads the failure.
    5. **Merge it,** once every check is green, on the same page: scroll down to the bottom of the pull request; click the merge dropdown, select **Squash and merge**, click **Squash and merge**; type a commit message or accept the default message if prompted; if the account has more than one email address, click the email address drop-down menu and select the address to use as the Git author email address; then click **Confirm squash and merge**. Expected: the pull request shows **Merged** (an on-screen check: GitHub's page does not describe the screen after the merge). If the page then offers **Delete branch**, click it. A few minutes later, `https://docs.russetleaf.dev/finance/spending/` shows the month.
12. **Return the clone to `main`,** in a block of its own, since `git pull` asks for a touch of the YubiKey plugged in (the SSH key, no PIN):

    ```bash
    cd ~/GitHub/russetleaf-docs
    git switch main
    git pull --ff-only
    git branch -D "pm-spending-$(TZ=America/New_York date +%Y-%m)"
    ```

    Expected: `Switched to branch 'main'`; after the touch, the pull lists `spending.md`, with its path, among the files updated; then `Deleted branch pm-spending-<yyyy-mm>`, since the squash merge leaves the local branch behind.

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

- GitHub: ["Accessing GitHub using two-factor authentication"](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/accessing-github-using-two-factor-authentication) (**Use security key**), checked 2027-01-01
- GitHub: ["Creating a pull request"](https://docs.github.com/en/pull-requests/how-tos/create-pull-requests/creating-a-pull-request), checked 2027-01-01
- GitHub: ["Merging a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/incorporating-changes-from-a-pull-request/merging-a-pull-request), checked 2027-01-01
- GitHub: ["Using query parameters to create a pull request"](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/proposing-changes-to-your-work-with-pull-requests/using-query-parameters-to-create-a-pull-request), checked 2027-01-01
- Google: ["Get Google's strongest account security with the Advanced Protection Program"](https://support.google.com/accounts/answer/7519408) ("requires security keys or passkeys for sign in"), checked 2027-01-01
- Google: ["Sign in with a passkey instead of a password"](https://support.google.com/accounts/answer/13548313) (passkey-first sign-in), checked 2027-01-01
- Google: ["Create, view, or download a file"](https://support.google.com/docs/answer/49114?hl=en&co=GENIE.Platform%3DDesktop) (**File → Download**, "Rename a file"), checked 2027-01-01
- Google: ["Export MIME types for Google Workspace documents"](https://developers.google.com/workspace/drive/api/guides/ref-export-formats) (CSV "first-sheet only"), checked 2027-01-01
- Google: ["Date and number formats"](https://developers.google.com/workspace/sheets/api/guides/formats) (the `yyyy`, `mm` and `dd` tokens), checked 2027-01-01
- Google: ["Format numbers in a spreadsheet"](https://support.google.com/docs/answer/56470?hl=en&co=GENIE.Platform%3DDesktop) (**Format → Number → Custom date and time**), checked 2027-01-02
- Google: ["How to use Google Drive"](https://support.google.com/drive/answer/2424384?hl=en&co=GENIE.Platform%3DDesktop) (the Drive home page and its "Search bar"), checked 2027-01-01
- Google: ["Search for files in Google Drive"](https://support.google.com/drive/answer/2375114?hl=en&co=GENIE.Platform%3DDesktop) (pressing Enter), checked 2027-01-01
- Google: ["How to use Google Sheets"](https://support.google.com/docs/answer/6000292?hl=en&co=GENIE.Platform%3DDesktop) (`sheets.google.com/create`), checked 2027-01-01
