# Documentation style guide

Every Markdown file in the RussetLeaf repos follows this guide, whoever writes it: the operator, Claude, or a Phase 2 coding agent. That covers the pages published at docs.russetleaf.dev and the files read only on GitHub, such as `README.md` and `AGENTS.md`. Checks enforce every rule they can, at commit time, right after Claude edits a file, and in CI ([Checks](#checks)). The reasoning is recorded in [ADR 1057](../phase-1-russetleaf-dev/adr/1057-documentation-style-guide.md).

## The base guide and the differences

The project follows the [Google developer documentation style guide](https://developers.google.com/style) for anything this page does not cover. Where the two differ, this page wins:

| Topic | Google's guide | This project | Why |
|---|---|---|---|
| Person | Second person ("you") | **Third person:** "the operator" for the person who builds and runs the platform, and the imperative for instructions | The documents describe one operator's platform and are also read by coding agents; "the operator" stays clear in both cases |
| Contractions | Encouraged | **None**, except inside quoted text | A formal register suits design records and runbooks used during incidents |
| Serial (Oxford) comma | Required | **Not used**, unless a list item itself contains "and" | Matches the existing documents; a comma is still added where it prevents a misreading |
| Punctuation with quotation marks | Inside the quotation marks | **Outside**, unless it belongs to the quoted text | Quoted text is often a literal UI message or command that must be copied exactly |
| Capital after a colon in a heading | Lowercase | **Capital after a numbered label** (`Step 4.1: Storage`, `Part 2: Create the GPG key`); lowercase after any other colon | The label and number are a prefix to the title, which starts with a capital |
| Word list | "administrator", "app", "command-line tool" | **"admin"**, **"application"** and **"CLI"** are also fine; the [word list](#word-list) below is the project's | These are the terms the tools themselves use (WordPress admin, the AWS CLI) |

## Voice and tone

- **Third person.** Write "the operator", name Claude or the coding agent when one is meant, and never use "you", "we", "us" or "I", except inside quoted text such as a sample prompt or a standard's own words, quoted word for word: text in double quotes, also over several lines, and blockquotes (`> ...`), but not the text of an alert, which is the project's own.
- **The imperative for instructions:** "Install the hooks", not "The operator should install the hooks".
- **The present tense.** Write "the job deletes old copies", not "the job will delete old copies".
- **No contractions:** "cannot", "does not", "it is".
- **Professional reasons only.** Justify decisions on technical, operational, security, cost or compliance grounds, never on personal or career ones.
- **No judgments of skill levels** about people or their work ("junior", "advanced").
- **Precise technical terms:** name a mechanism as an RFC, the vendor's documentation or industry documentation names it ("Google sign-in (OIDC)", "password sign-in"), never with an informal label ("Google route", "password path"). When a term is needed and not settled, look it up and add it to the [word list](#word-list).
- **Written for a build from scratch:** procedures describe building the project from nothing; steps that only move an existing setup belong in the working session, and history belongs in ADRs and the decision log.
- **American English spelling:** write "license", "favor", "color", "behavior", "organization", "analyze", "catalog" and "defense", not "licence", "favour", "colour", "behaviour", "organisation", "analyse", "catalogue" and "defence". Text quoted from a source keeps the source's spelling, word for word, and so do proper names and the titles of sources, such as the "National Cyber Security Centre" or ISO/IEC 27002's control "Labelling of information". Vale's `RussetLeaf.AmericanSpelling` rule reports the common British spellings ([Checks](#checks); [decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-29).
- **Plain, exact words.** Leave out "simply", "just", "easy" and "obviously"; state the number, the setting or the command instead of "some", "a few" or "properly".

## Page structure

- **One H1 per page:** the page title, on the first line. The file name is the title in lowercase with hyphens (`break-glass-kit.md`).
- **An opening paragraph** under the title says what the page is and when to use it.
- **Heading levels:** H2 for sections, H3 for subsections, H4 only when unavoidable. Never skip a level.
- **Sentence case:** capitalize the first word and names only (`Alerting and notifications`, not `Alerting And Notifications`). A numbered label is followed by a capital (`Part 2: Create the GPG key`); any other colon is followed by lowercase (`Availability levels: on-premises environment without HA`).
- **No punctuation at the end of a heading,** and no links in headings.
- **Fixed heading formats** that tools read stay exactly as they are: plan steps as `### Step <n>: <title>`, with **Do:** and **Test:** paragraphs ([plan format](#document-types)), and ADR titles as `# ADR <number>: <title>`.
- **Changing a heading changes its anchor.** Search the repo for links to the old anchor and update them in the same change.

## Lists

- **Numbered lists** only for steps done in order, and for a spec's decisions, which are numbered because answers refer to them ("2A"). Number them `1.`, `2.`, `3.`.
- **Bulleted lists** (`-`) for everything else.
- **Alphabetical order** for lists and table rows of names (accounts, services, channels, tools, files) whose order carries no meaning, so a reader can find an item and check that none is missing. Where the order does carry meaning (priority, severity, the order of steps or of recovery), keep it and say what it is.
- **A bold lead-in** for items that start with a term or a label: `- **Term:** the explanation.` The text after the colon starts with a capital when it is a full sentence, and with lowercase otherwise; keep one form within a list.
- **Parallel items:** every item in a list has the same grammatical form, either all full sentences ending with a period or all fragments without one.
- **Nesting:** four spaces per level, at most two levels below the top.
- **A blank line** before and after every list. Without it, the site renders the list as part of the paragraph above.
- **More than about six items,** or items with several attributes each, usually read better as a table.

## Tables

- Use a table to compare several items across the same attributes. Prose that only happens to have two parts stays prose.
- Every table has a header row, and each cell holds a phrase or a short sentence, not paragraphs or lists.
- No `|` inside a table cell, even inside code: write the alternatives out (`Env=prod` or `Env=staging`).
- A blank line before and after every table.

## Code, commands and names

- **Fenced code blocks** always name their language: `bash`, `yaml`, `hcl`, `json`, `python`, or `text` for directory trees, diagrams drawn in characters and command output.
- **Commands are copyable:** no `$` prompt, one command per line, and output in a separate `text` block.
- **Files are edited with `vim`,** the editor the [workstation setup script](../phase-1-russetleaf-dev/plan.md#1-run-the-setup-script) installs: every step that has the operator open a file to edit it gives the `vim` command (`vim <path>`, saved with `:wq`), in guides and in step-by-step instructions given in a chat session alike, never another editor.
- **Key bindings are `vi` keys only:** every key binding given to the operator, in a guide, a script's setup (such as `tmux`'s `mode-keys vi`) or a chat session, uses `vi` keys, never `emacs` keys (the operator's rule; decision log, 2027-01-01).
- **Placeholders** use angle brackets with lowercase words joined by hyphens: `<owner>`, `<account-id>`. Placeholders replace every private value ([private details](#private-details)).
- **Inline code** for commands, file names and paths, repo names, packages and tools whose names are written in lowercase (`kube-prometheus-stack`, `terraform-docs`, `apache_exporter`), settings and values, labels and tags (`Site=dev`), environment variables, AWS regions (`us-east-1`) and Slack channels (`#rl-critical`).
- **Product names** stay in plain text and are spelled as their makers spell them: OpenTofu, GitHub, Argo CD, YubiKey, Google Account, Cloudflare Tunnel. The [word list](#word-list) and the Vale vocabulary hold the project's spellings.
- **Bold** marks the few words a reader scanning the page needs: a decision, a setting's name, a warning. *Italics* are for a term being introduced, or a sample prompt.

## Links and references

- **References are links.** Every mention of an ADR or an existing document is a Markdown link, such as [ADR 1032](../phase-1-russetleaf-dev/adr/1032-defense-in-depth.md); a file that does not exist yet (a planned runbook, a file in another repo) appears as a plain path in code. `tools/check_doc_links.py` enforces this.
- **Relative links** between pages under `docs/`. Files outside `docs/` (scripts, `AGENTS.md`) are not on the site, so link to them with their full GitHub URL. In the code repos (`russetleaf-gitops`, `russetleaf-infra`, `russetleaf-wordpress`), an ADR or another page of this site is linked by its published address, such as [ADR 1041](https://docs.russetleaf.dev/phase-1-russetleaf-dev/adr/1041-naming-convention/), since the file is not in that repo; relative links stay for the repo's own documents.
- **Link text names the target** ("the [server network setup guide](../phase-1-russetleaf-dev/setup/server-network.md)"), never "here" or "this link".
- **External links** use `https://` and point to the page that holds the fact, not a home page.
- **References:** every setup guide ends with a `## References` section listing the official pages its steps follow, and from step 9.2 every ADR lists the pages a decision rests on (prices, plan limits, terms, features). Each item names the publisher, quotes the page title as the link text and gives the date the page was last read: `- Cloudflare: ["Enable DNSSEC"](https://developers.cloudflare.com/registrar/get-started/enable-dnssec/), checked 2026-11-12`. Read a page before citing it, never cite from memory, and change the date whenever the page is read again. An ADR whose decision rests only on the project's own reasoning lists the single item `- None: this decision rests on the project's own reasoning, checked YYYY-MM-DD.`, and its References section is its last. A standard that cannot be read free of charge is cited through the free pages actually read (its publisher's catalog page or preview, or a summary by a named source), each dated; the document says its terms come from those pages. The security documents under `docs/security/` and the runbooks under `docs/runbooks/` follow the same rule in any `## References` section they have, though the section is not required there. `tools/check_doc_style.py` fails a setup guide or an ADR without the section or with an undated item, an ADR whose References section is not its last, an undated item in the References section of a security document or a runbook, and, in any of these, the old undated form for a sold standard ("a paid standard; not quoted here"). Inline links stay where one step depends on one page.

## Setup guides

- **Exact steps, each with its expected result:** every procedure is written as exact numbered steps, each with its full click path or complete commands and an **Expected** result the operator can compare with the screen; it never points to another procedure instead of giving it ("follow Part 5 of the server network guide", "do the subscriptions"), but copies the steps in.
- **Full URLs:** every step done in a browser gives the full URL of the page to open, as a link (for a pull request, `https://github.com/<org>/<repo>/pull/<n>`), never only a name or a number. An AWS sign-in names all three parts: the AWS access portal and its address, the IAM Identity Center user and its Bitwarden item, and the account with the permission set.
- **Every password prompt is named exactly:** a step that makes the operator enter a password, passphrase, PIN or touch says, in the step itself, what prompts (`sudo`, `bw unlock`, GnuPG, a sign-in page), what it asks for, in order (a YubiKey touch, then the workstation login password), and where the value is (its exact Bitwarden item, or "from memory"), never "the password".
- **Full click paths:** each step gives the path from the service's home page or dashboard to the setting, with the labels the service shows (**Admin home → Security → Security settings → Sign-in settings**), and names the setting and the value to choose. It states every selection the screen needs, including what must be selected inside a view before a menu or button applies to it, and explains anything on screen that could look like a mistake; vendor documentation often assumes a default selection. Where the labels are not documented, the step says so, and the labels seen on screen are recorded in the guide when the step is carried out.
- **The click-path note,** after the opening paragraph of every guide that uses a web console:

    ```markdown
    > [!NOTE]
    > The click paths in this guide are those the services showed when the procedure was last carried out. Providers change their consoles without notice, and their own documentation can lag behind the console. Before following a path, check the provider's current documentation, linked in each part; where the screen still differs, follow what it shows and fix this guide to match.
    ```

- **Names are given, never left to the reader:** every step that creates something named (a host, an account, a Bitwarden item, a key, a file, a cloud resource) gives its exact name, following the [naming standard](naming.md) ([ADR 1065](../phase-1-russetleaf-dev/adr/1065-naming-standard.md); machines by [ADR 1041](../phase-1-russetleaf-dev/adr/1041-naming-convention.md)). Where the standard does not cover it, propose a rule for the standard first and ask the operator; never write a placeholder such as "a new item for the router", which two people following the guide would fill in differently.
- **Every generated secret is specified exactly:** a step that creates a password, passphrase or PIN names its kind from the account sign-in guide's [generated passwords and passphrases](../phase-1-russetleaf-dev/setup/account-sign-in.md#generated-passwords-and-passphrases) and states its length and characters in the step itself, such as "an account password (24 characters: `A-Z`, `a-z`, `0-9` and `!@#$%^&*`)" or "a passphrase (six words, separated by `-`, capitalized, with a number)"; never "a password generated in Bitwarden" alone, or a range such as "six or more words". A new kind of secret is added to that table first. Secrets generated by software state the generator's length and characters in the step that configures it.
- **Every Bitwarden item is checked once it is saved:** a step that creates a Bitwarden item is followed directly by a step that checks it, as the account sign-in guide's [check of a new Bitwarden item](../phase-1-russetleaf-dev/setup/account-sign-in.md#checking-a-new-bitwarden-item) describes, written out in the procedure: that it is found by its exact name (the CLI's commands where the procedure already has the CLI, otherwise the check in the app), and that it works, by using the value from the item once as that section's table sets out. A step that replaces a value checks the new one the same way and that the old one is refused. Its expected result names the item, the fields it should have and the result of using it.
- **Every second factor is tested before moving on:** a guide that sets up a second factor for an account ends that part with a sign-in that uses it, after signing out: one sign-in per security key (YubiKey), with only that key plugged in, and one with the authenticator code where a code is the second factor. Its checks say so. Setting up a factor shows only that the service accepted it, not that a sign-in asks for it and succeeds.
- **Console steps follow the screen:** a step done in a web console or app lists its actions in the order the operator meets them on the screen, from the service's home page, never read-only checks in one part and the change in another that sends the operator back; each change names the button that saves or confirms it (**Save**, **Update**), and what the screen shows once it is saved; a step that changes a setting through a dialog names the fields of the dialog and its final button exactly, as the vendor's documentation gives them (such as **Change default permission to Read**), never "the confirm button", or, where the vendor does not document the dialog, says so and describes how to recognize the button (where it sits, the text it shows, a field that must be filled before it is enabled); a read-only check of a setting is made on the screen where that setting is changed, in the same pass ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-27).
- **Prerequisites and read-only checks first:** a procedure starts with read-only steps that confirm the state it assumes, and gives the commands for every prerequisite (the WireGuard tunnel, an AWS sign-in, unlocking Bitwarden) rather than assuming it.
- **Safe to paste:** consecutive commands with nothing to do between them share one code block; a command that prompts has a block of its own; no step asks the operator to copy a value and then paste a command before using it.
- **Every block sets what it needs:** every copied block sets the variables it needs itself (the Bitwarden data folder, a profile, a path, an ID found again by name), since a hand-off logs each block that does not prompt in a child shell, whose variables, `export`s and `cd`s do not reach the next block. A block whose purpose is to set variables later blocks use (secrets loaded for OpenTofu, a folder in memory) or to `unset` them is copied on its own and not logged, and the guide says so ([decision log](../phase-1-russetleaf-dev/plan.md#decision-log), 2026-12-28).
- **The same standard in a chat session:** step-by-step instructions given to the operator in a chat session follow these rules too, written out in full rather than pointing to a part of a guide, and the chat protocol (one step at a time, the checked clipboard copy, the logging wrapper, `ssh -T` last, the next reply written out) in the [`handoff` skill](https://github.com/russetleaf/russetleaf-docs/blob/main/.agents/skills/handoff/SKILL.md), which Claude Code reads through the link `.claude/skills/handoff` ([`AGENTS.md`](https://github.com/russetleaf/russetleaf-docs/blob/main/AGENTS.md)).
- **Verified against the real procedure:** when a step is carried out and the screen differs from the guide, or from the provider's documentation, the guide is changed to what the screen showed.

## Notes and warnings

Write a note or a warning as a GitHub-style alert: a blockquote whose first line is the marker alone, `> [!NOTE]`, `> [!IMPORTANT]` or `> [!WARNING]`, with the text on the lines that follow, each starting with `>` and a space:

```markdown
> [!NOTE]
> The click paths in this guide are those the services showed when the procedure was last carried out.
```

- **Three types only:** `NOTE` for information the reader should notice even when skimming, `IMPORTANT` for what the reader needs to reach the goal, and `WARNING` for what must be done or avoided to prevent a problem, as GitHub defines them. GitHub's other two types are not used: `TIP` overlaps `NOTE`, and `CAUTION` overlaps `WARNING`, and a small set keeps the choice between them clear.
- **The marker in capitals** and on its own line, with no title after it: Zensical recognizes only the uppercase marker, and GitHub and GitLab accept it.
- **Rendered on all three:** GitHub and GitLab show the alert as a styled block, and the site does too, through the `pymdownx.quotes` extension with `callouts` turned on in `mkdocs.yml`.
- **No `!!! note` blocks:** Zensical's admonition syntax shows as plain text on GitHub and GitLab. `tools/check_doc_style.py` fails an admonition, a paragraph that starts with a bold note label such as `**Note:**`, and an alert of another type or in lowercase.

The update notes at the top of an ADR stay blockquotes that start with a bold label naming the source of the change and its date, `> **Update (<source>, YYYY-MM-DD):**`, or the date alone when the note itself is the record; the source is a link to the decision log, the ADR or spec that made the change, or the plan step (`> **Update ([decision log](../plan.md#decision-log), 2026-12-27):**`), since they record a change to the ADR rather than warn the reader.

## Word list

| Use | Not | Notes |
|---|---|---|
| the operator | `you`, `the user` | The person who builds and runs the platform |
| break-glass kit | `emergency kit` | The offline copies of the credentials needed to recover the project |
| `ci` | `CI` (for the environment) | `ci` (lowercase) is the test environment and its kind clusters; CI is continuous integration |
| sign in (verb), sign-in (noun) | `log in`, `login` | A login name is still a "login" when it is the thing stored |
| set up (verb), setup (noun) | `setup` as a verb | "Set up the router"; "the router's setup" |
| email | `e-mail` | |
| Google Account | `Google account` | Google's own name for the account |
| open-source (before a noun), open source (after) | `opensource` | "an open-source tool"; "the tool is open source" |
| for example, that is, and so on | `e.g.`, `i.e.`, `etc.` | No Latin abbreviations |
| critical alerts | `criticals` | |
| security key | `passkey` (for a YubiKey) | A hardware key such as the operator's YubiKeys, whatever a service's menu calls it; name the menu as the service shows it |
| phone passkey | `passkey` (unqualified) | A passkey stored on a phone or in a password manager |
| Google sign-in (OIDC) | `Google route`, `Google path`, `Google login`, bare `OAuth` | Federated sign-in with a Google Account over OpenID Connect, the authentication layer on OAuth 2.0; write "(OIDC)" on first use in a document. OAuth 2.0 alone means authorization (an OAuth client, scopes, tokens) |
| password sign-in | `password route`, `password path` | A service's own username and password, with the service's own second factor |

## Numbers, dates and units

- **Numbers:** spell out zero to nine in running text ("three nodes"), and use numerals for 10 and above, and always with units, versions, steps and money ("4 hours", "step 2.0", "$50").
- **Units:** a space between the number and the unit: `16 GB`, `2.5 GHz`, `15 minutes`; no space before `%`.
- **Ranges** use an en dash with no spaces: `11–19 hours`, `November 3–4`.
- **Dates:** ISO format (`2026-11-07`) in tables, logs and ADR headers; written out in prose (`November 7, 2026`); with the weekday in the roadmap (`Tue, Nov 3, 2026`). No ordinals such as "the 5th".
- **Ellipses:** none in prose. End an example list with "and so on", or introduce it with "such as".

## Document types

Each kind of document has a fixed shape. Start a new one from its template or from an existing example.

| Document | Where | Starts from | Required parts |
|---|---|---|---|
| ADR | `docs/phase-<n>-<site>/adr/<number>-<slug>.md` | [ADR template](../adr/0000-template.md) | Status, date, scope and phase; context, decision, alternatives, consequences, when to revisit. Listed in the [overview](../overview.md)'s index, the `nav` in `mkdocs.yml` and the plan's ADR table |
| Plan step | The phase's `plan.md` | An existing step | `### Step <n>: <title>`, **Do:** and **Test:** paragraphs, and a matching progress-checklist row, which `tools/plan_to_issues.py` reads |
| Setup guide | `docs/phase-<n>-<site>/setup/<topic>.md` | [AWS management account setup guide](../phase-1-russetleaf-dev/setup/aws-management-account.md) | The [click-path note](#setup-guides), what to have ready, numbered steps with the full click path to each setting, checks that match the plan step's test, and what to do if something goes wrong |
| Runbook | The repo that runs the component | An existing runbook | Listed in the [runbook index](../runbooks.md), the only index |
| Spec | `docs/specs/` | [Spec template](../specs/TEMPLATE.md) | The template's sections |
| Standard | `docs/standards/` | The [bash script standard](bash.md) | The rules, a reason for each, the checks that enforce them, and its ADR |

## Markdown for GitHub and the docs site

The same files render on GitHub and on docs.russetleaf.dev (Zensical). Write only what renders correctly in both:

| Topic | Rule |
|---|---|
| Nested lists | Indent four spaces; Zensical needs four, GitHub accepts either |
| Lists and tables | A blank line before and after |
| Notes and warnings | A GitHub-style alert, `> [!NOTE]`, `> [!IMPORTANT]` or `> [!WARNING]` (GitHub, GitLab and the site render it); never `!!! note` ([Notes and warnings](#notes-and-warnings)) |
| Diagrams | Mermaid in a `mermaid` code block (both render it), or a `text` block |
| Task lists | `- [ ]` and `- [x]` (both render them) |
| Links outside `docs/` | Full GitHub URLs |
| HTML | None, except comments (`<!-- -->`) for instructions to the writer, as in the templates |

## Private details

The repos are public. Never write secrets, AWS account or Organization IDs, personal email addresses or phone numbers; write placeholders such as `<name>+rl-management@<domain>`, and keep the real values in Bitwarden, the project's password manager.

## Checks

| Check | What it enforces | Pre-commit | Claude Code hook | CI |
|---|---|---|---|---|
| **Vale** (`.vale.ini`, the Google style package and the project's vocabulary) | Spelling, the capitalization of product names, Latin abbreviations, first person, future tense, ellipses, units and ordinals; American spelling through the project's rule `RussetLeaf.AmericanSpelling` (`.vale/styles/RussetLeaf/AmericanSpelling.yml`) | Yes | Yes | Yes |
| `tools/check_doc_style.py` | Second person, contractions, sentence-case headings, dated references, and notes and warnings as alerts (no `!!! note`, no bold `**Note:**` label, only the three alert types) | Yes | Yes | Yes |
| `tools/check_doc_links.py` | References to ADRs and documents are links | Yes | Yes | Yes |
| **markdownlint** (`.markdownlint-cli2.yaml`) | Heading levels and style, one H1, `-` bullets, list numbering and indentation, blank lines, code-block languages, emphasis style | No | No | Yes |
| `zensical build --strict` | Broken links and anchors on the site | No | No | Yes |

In CI, every repo runs the first four through the reusable [`doc-checks.yml` workflow](https://github.com/russetleaf/russetleaf-docs/blob/main/.github/workflows/doc-checks.yml), pinned to a commit of `russetleaf-docs` (with `bash-checks.yml` and `security-checks.yml`, from each repo's `ci.yml`), which also fails when a repo's copies of the doc tools, `.vale.ini`, `.markdownlint-cli2.yaml`, the vocabulary or the project's Vale rule `.vale/styles/RussetLeaf/AmericanSpelling.yml` differ from the ones here; the strict build runs only in `russetleaf-docs`, the one repo with a site. A change to a shared file, a new vocabulary word included, is made here, then copied to the other repos.

Run them locally before pushing:

```bash
pre-commit run --all-files
zensical build --strict
sudo docker run --rm -v "$PWD":/workdir davidanson/markdownlint-cli2:v0.14.0
```

The markdownlint command uses Docker because the workstation does not install Node.js; its version matches the one CI runs. It runs through `sudo` because the operator is not in the `docker` group, whose membership "grants root-level privileges to the user" ([Docker's post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/)); a coding agent relies on CI's markdownlint job instead. Vale needs its style package once per clone: run `vale sync`.

**When a check is wrong:**

- **A product or tool name that Vale flags as a spelling mistake:** add it to `.vale/styles/config/vocabularies/RussetLeaf/accept.txt` in `russetleaf-docs`, then copy the file to the other repos, one name per line, spelled exactly as it should appear. The heading check uses the same list.
- **A British spelling that must stay,** in a blockquote from a source, a proper name or the title of a source: text in double quotes is already skipped; otherwise put `<!-- vale RussetLeaf.AmericanSpelling = NO -->` and `<!-- vale RussetLeaf.AmericanSpelling = YES -->` around the passage, or, for a name or title used in several documents, add it to the rule's `exceptions`, with its source in a comment.
- **A line that must break a rule,** such as a quoted command: end it with `<!-- style: allow -->` for `check_doc_style.py`, or put `<!-- vale off -->` and `<!-- vale on -->` around the passage for Vale, with a comment that says why.

## Changing this guide

A change to a rule changes this page, the checks that enforce it and the existing documents that break it, in one commit, and adds a row to the [decision log](../phase-1-russetleaf-dev/plan.md#decision-log); a change to the approach updates [ADR 1057](../phase-1-russetleaf-dev/adr/1057-documentation-style-guide.md).
