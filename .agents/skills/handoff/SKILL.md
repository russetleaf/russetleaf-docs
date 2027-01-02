---
name: handoff
description: Use whenever giving the operator steps, commands, a hand-off or a clipboard copy in a chat session, that is, any step the operator is asked to carry out. Sets out how each step is written, copied to the clipboard, checked, logged and answered.
---

# Hand-off protocol

A hand-off is any step the operator is asked to carry out in a chat session. It meets every rule of the [documentation style guide's "Setup guides" section](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/standards/documentation.md#setup-guides) (exact steps with an **Expected** result, prerequisites, full URLs, names given, the Bitwarden item check, console order); read that section before the first step. The rules below add the chat protocol, the copy-and-check rules first. The Stop hook (`tools/claude_open_items_hook.py`) checks part of them after every turn.

## Copy and check

1. **One step at a time.** List every step for review, then put the first step's commands on the clipboard with `wl-copy`. Every step with commands is copied in the reply that gives it, never only on request. Each reply "Step N done, copy Step M" reports step N's result, from its log, and copies step M, until the last step.
2. **The copy is checked, never assumed.** Write the block's exact text to a file (the Write tool, or a `cat > <file> <<'EOF'` here-document), copy it with `wl-copy -n < <file>`, then check the clipboard against the same, unchanged file in exactly this form, with no `||` fallback on the line:

    ```bash
    wl-paste -n | cmp -s - <file> && echo copied
    ```

    Say a step is on the clipboard only after reading that the check printed its word in the same turn. When the operator may have copied something since (a pasted error, a warning), copy the step again and check it again before saying so.
3. **`wl-copy` inside a copied block, or in a guide's commands, discards its output:** `wl-copy -n < <file> >/dev/null 2>&1`, since it stays running to serve the clipboard and would hold the logging pipe open.
4. **A copied block holds only commands,** never a secret, and never asks the operator to copy a value and then paste a command before using it (pasting replaces the clipboard).
5. **Every copied block that does not prompt is logged,** wrapped as a whole in one wrapper, so that the agent reads its output instead of asking for a paste:

    ```bash
    { <commands>; } 2>&1 | tee ~/.local/state/russetleaf/handoff/step-<n>.log
    ```

    The operator replies `next` or `check` without pasting. The wrapper exists only in what is copied, never in code or guides. Delete the logs at the end of the session.
6. **Each logged block sets what it needs.** The braces run in a child shell, so nothing a logged block sets, exports, clears with `unset` or changes with `cd` reaches the next block. A block whose purpose is to set, `unset` or `cd` for later blocks is copied on its own and not logged; it holds only `cd`, `export` and `unset` lines, with no chain, no prompt, no command substitution (`$(` or a backtick) and no pipe. `source` and `.` run a file, so they are logged.
7. **A command that prompts has a block of its own,** since the next pasted line would become its answer: `sudo`, `ssh-add`, `read`, `passwd`, `bw unlock`, `bw login` or `ssh -T git@github.com`, alone, with no `&&`, `;` or pipe, and not logged. One more form is allowed: a single `export` line whose command substitution runs `bw unlock` or `bw login`, such as `export BW_SESSION="$(bw unlock --raw)"` in rule 3 of "Writing each step", alone in its block, with nothing else in it but `#` comment lines, and not logged. `sudo`, `ssh-add`, `read` and `passwd` are recognized only at the start of the line, so they never go inside an `export` line.
8. **`ssh -T git@github.com` comes last.** When the agent's next action needs the operator's SSH connection (a push, a pull or a fetch), `ssh -T git@github.com` is the last line of the step's copied block, after the logging wrapper, so the operator touches the key once the other commands have run and replies `ssh open`. When the step has no other commands, it is a block of its own, shown and copied the same way. Never ask for the connection separately, in prose.
9. **Every message ends with the next reply written out,** such as `Step 3 done, copy Step 4`, `next` or `ssh open`, so the operator can accept it. It may answer a decision only when the same message holds that decision's full brief: a "Decision" heading naming the step, a quoted passage with its URL, Options A and B, and a Recommendation heading with its **Why** and **Why not the others** parts, as the [`decision-brief` skill](../decision-brief/SKILL.md) sets out.
10. **`next` means the step is done** and its result matched every **Expected**: copy the next step's commands at once, in the same reply that shows them. When a result differed, the operator writes it out, or replies `check` when the screen shows a problem; read the log before answering.

## Writing each step

1. **Written out in full, every time:** exact numbered steps, each with its full click path or complete commands and an **Expected** result, including every prerequisite with its own commands (the WireGuard tunnel, an AWS sign-in, unlocking Bitwarden). Never point to a procedure instead of giving it ("follow Part 5 of the server network guide", "do the subscriptions"). An AWS sign-in names the AWS access portal and its address, the IAM Identity Center user and its Bitwarden item, and the account with the permission set. A browser step gives the full URL of the page as a link, such as `https://github.com/<org>/<repo>/pull/<n>`, never only a name or a number.
2. **Every password prompt is named exactly,** in the step itself, every time: what prompts (`sudo`, `bw unlock`, GnuPG, a sign-in page), what it asks for, in order (a YubiKey touch, then the workstation login password), and where the value is (its exact Bitwarden item, such as `rl-onprem-ws01 - login`, or "from memory"), never "the password" or "your password".
3. **Bitwarden is unlocked once per terminal.** The logged block before any step that reads from Bitwarden checks it:

    ```bash
    [ "$(bw status | jq -r .status)" = unlocked ] && echo "Bitwarden unlocked" || echo "Bitwarden LOCKED"
    ```

    Hand over the unlock, `export BW_SESSION="$(bw unlock --raw)"` in a block of its own, only when it prints `LOCKED`; never ask for the master password again in a terminal that has a session.
4. **Every Bitwarden item is checked once it is saved,** by the step right after, as the style guide's rule and the account sign-in guide's check of a new Bitwarden item set out: found by its exact name, and works when its value is used once. Its **Expected** is never only the operator's word that the item exists.
5. **Read-only checks first:** a hand-off that changes an account, a console or a system starts with read-only steps that confirm the state it assumes (which account is signed in, which branch is checked out, whether the thing already exists), and says what to do if the state differs.
6. **Console steps follow the screen:** actions in the order the operator meets them on the screen, from the service's home page; read-only checks on the screen where the setting is changed, in the same pass; each change names the button that saves it (**Save**, **Update**) and what the screen shows once saved; the fields and final button of a dialog named exactly from the vendor's documentation, never "the confirm button", or the step says the dialog is not documented and how to recognize the button.
7. **Folders with an `.envrc`:** a command that needs one runs as `direnv exec <folder> <command>` inside the logged block, after a check in the same block that the variable it needs is set (`direnv exec <folder> sh -c '[ -n "${TF_VAR_state_passphrase}" ]' && echo set`). A bare `cd` into such a folder ends a block only when the operator is to stay there; the next block's logged part then checks the variables direnv set (`env | grep -E '^TF_VAR_state_passphrase=' | cut -d= -f1`), and the operator never pastes the lines direnv prints.
8. **Filters are tried first:** a command that filters output (`grep`, `tail`, `jq`) is tried by the agent on real or sample output where it can be, and filters an OpenTofu result line with `-no-color` and `2>&1`, never with `tail -1`.
9. **Lookups the agent can do are not handed over:** ask the operator only for what needs their hands, eyes or credentials (a machine's screen, a console behind a sign-in, a physical label).
10. **Files are edited with `vim <path>`,** never another editor.
11. **The clone is shared:** commit the agent's work before any step that switches branches or pulls, and check `git branch --show-current` with every commit.
12. **Merges and approvals list every pull request:** a hand-off to merge or approve pull requests gives each pull request's full GitHub URL as a clickable link, in merge order, with its check state (decision log, 2026-12-30). A merge batch names each pull request's **Update branch** click when its branch is behind `main`, in the merge form (the button, or **Update with merge commit**), never **Update with rebase**, and only for the pull requests in that batch ([agent setup README](https://github.com/russetleaf/russetleaf-docs/blob/main/docs/agents/README.md#keeping-agent-branches-current); decision log, 2027-01-02).

## OpenTofu plans for review

1. **Saved as text, never pasted:** the hand-off saves the plan with `tofu show -no-color <plan> > <scratchpad>/<name>.txt`; the agent reads that file, never asking for a paste, searches it for secrets first, masks account IDs and addresses in anything it shows, and deletes it after the apply.
2. **A root module CI does not plan** (`bootstrap/`, `envs/onprem`, `envs/org`, `envs/security`) is also checked, in the same logged block, with `tools/check_plan.py` on its JSON, run with the root module's AWS profile (`AWS_PROFILE=<profile>`, since the folder's `.envrc` gives one to OpenTofu only and Access Analyzer is called through the AWS CLI). The JSON is written to `/dev/shm` and deleted at once, since it holds sensitive values in clear; the agent reads only the tool's output, and the apply waits for `0 problem(s)` (decision log, 2026-12-25).
3. **A policy unknown until the apply** (one that depends on a resource the same apply creates) is passed with `--allow-unknown <address>` and checked right after the apply with `get-key-policy` or `get-policy` plus Access Analyzer's `validate-policy` (decision log, 2026-12-27).

## Layout in a terminal

1. A blank line before and after every code block.
2. Each step is its own paragraph starting with a bold label (**Step 3. Plan.**), since Markdown lists render without blank lines between items in a terminal.
3. Every block for the operator is fenced and tagged `bash`; never an indented block, which the hook cannot tell from a nested list item. A block shown but not to be run is tagged `text`, or follows a line that is "Example:", "Output:" or "Expected:".
4. Consecutive commands with nothing to do between them share one block, with the expected results after it; split a block only where something must happen in between.
