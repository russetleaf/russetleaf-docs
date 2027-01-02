# Operator console

This guide opens `rl-console`, the operator console, the preferred way to run primary AI development, currently configured for Claude Code. It is a `tmux` session that keeps the conversation with Claude Code apart from the background work. Claude Code runs in one pane, where the operator types; four more panes show the conversation alone, the decisions and the pace, the background agents and the full open-items list, each from the session's transcript and the state files in `~/.local/state/russetleaf/`. The console was approved with the quiet-interface decisions 1, 2 and 4, answered on December 31, 2026.

## The layout

The window `work` has two panes on top, splitting the width about 55 to 45, and three on the bottom, each a third of the width; a second window, `shell`, holds a spare shell.

```text
+------------------------------------+-------------------------------+
| 1 claude                           | 2 conversation                |
|   Claude Code in focus view;       |   the operator's messages     |
|   the operator types here          |   and the replies to them     |
|                                    |                               |
+----------------------+-------------+--------+----------------------+
| 3 decisions,         | 4 agents             | 5 open items         |
|   approvals and pace |   background work    |   open-items.md,     |
|                      |                      |   scrollable         |
+----------------------+----------------------+----------------------+
```

| Pane | What it shows | Command | Refresh |
| :- | :- | :- | :- |
| `1 claude` | Claude Code in the fullscreen renderer and focus view: the last prompt, a one-line summary of tool calls and the final reply | `env CLAUDE_CODE_NO_FLICKER=1 claude --session-id <id> --settings '{"viewMode":"focus"}'` | Live |
| `2 conversation` | The operator's messages and the replies that end them, in New York time; tool calls, task notices and turns started only by agents are left out, and a notice that arrives in the middle of the operator's turn does not hide that turn's reply | `python3 tools/claude_console.py conversation --follow --repo <repo> --session <id>` | Every second |
| `3 decisions, approvals and pace` | First the usage and pace line of the status bar and the runs waiting for a deployment approval, so they always show; then the first 15 items of the **Decisions** section of `open-items.md`, two lines each when they all fit, otherwise as many as fit the pane, one line each, under `Decisions: first <n> of <m> shown` | `watch -t -n 10 python3 tools/claude_console.py decisions` | Every 10 seconds |
| `4 agents` | The background work Claude Code last reported to the hooks (`background-tasks.json`), grouped by session when more than one is listed, with how old the list is: each agent as `NEEDS YOU` (stopped and waiting on the operator, in bold reverse video), `ERROR` (ended failed or killed in the last hour, in bold), running or finished, in that order, with the reason under each `NEEDS YOU` and `ERROR` line | `watch -c -t -n 5 python3 tools/claude_console.py agents --ansi --notify` | Every 5 seconds |
| `5 open items` | The whole of `open-items.md`, scrollable; `q` quits it | `python3 tools/claude_console.py openitems` | Reloads when the file changes, keeping the scroll position |

- **Fullscreen and focus view are set for this launch only:** the environment variable `CLAUDE_CODE_NO_FLICKER=1` starts Claude Code in the fullscreen renderer, and `--settings '{"viewMode":"focus"}'` starts it in focus view, which "needs the fullscreen renderer" in the terminal. Neither changes `~/.claude/settings.json`. The console never switches renderers with `/tui fullscreen`, which Claude Code refuses while background work runs ("Cannot switch renderers while work is running in the background", on Claude Code's errors page); Part 2 uses only `/tui` with no argument, which, by the fullscreen page, prints "which renderer is active" and switches nothing.
- **Pane 2 follows the session pane 1 starts:** the launcher gives Claude Code a new session ID with `--session-id` and passes the same ID, and the clone's path with `--repo`, to the conversation pane.
- **Pane 4 needs the quiet-interface hooks:** `background-tasks.json` is written only by `tools/claude_tasks_hook.py`, which the clone's `.claude/settings.json` runs on `Stop` and `SubagentStop`; without it, pane 4 shows `no data yet`. The `NEEDS YOU` and `ERROR` states come from the file's version 2, which gives each task an `attention` (`null`, `needs_you` or `error`) and an `attention_reason`, and each session a `recent` list of the tasks that ended failed or killed in the last 60 minutes; with a version 1 file, pane 4 shows every task as running.
- **Desktop notifications, only when pane 1 is not on screen:** after each drawing, pane 4 checks for four events and sends a desktop notification with `notify-send`, as the project's reminders do, for each new one: a usage stop (a window whose reading calls for it, by the same rule as the stop itself), the SSH connection to GitHub closing, a new first item in the **Decisions** section of `open-items.md`, and an agent newly marked `NEEDS YOU`. The usage stop is sent as critical, which GNOME keeps on screen until dismissed; the others are sent as normal, which GNOME shows for a few seconds and keeps in the notification list. The first item counts as new only when its marker (its ID, such as `0a1n.`, or its rank) or the first 80 characters of its text change, counted after every duration is removed (a number, with or without `~`, a decimal or a range such as `1-2`, followed by `min`, `minutes`, `m`, `h`, `hr`, `hrs`, `hour` or `hours`, with `agent` allowed between them, as in `Estimate 5 min`, `waited 2 h` or `1.5 agent hours`), along with bold marks and extra spaces; so an edit to its estimate or to how long it has waited is not new, and a new item under a marker used before, or one that starts with the same word as the last (such as `SECURITY`), is. A notification is sent only when pane 1 is not the active pane of the window `work`, the window `shell` is current, or no terminal is attached; an event that happens while pane 1 is on screen is not sent, then or later. Each event notifies once: what was seen is kept in `~/.local/state/russetleaf/console-notified.json`, and the first check after that file is created sends nothing. The check runs in pane 4, so it starts and ends with the console and needs no process of its own.
- **How the SSH check works:** the workstation's `~/.ssh/config` keeps one shared connection to GitHub open for 10 minutes after its last use (`ControlMaster auto`, `ControlPersist 10m`; [workstation YubiKey setup](workstation-yubikey.md)). Pane 4 runs `ssh -O check git@github.com`, which, by `ssh(1)`, asks the master process to "check that the master process is running"; it opens no connection and needs no touch of the security key. The notification is sent when the master was running at the last check and is not now, once for each closing. Since the master also ends 10 minutes after every burst of pushes, most closings need nothing: the console cannot see whether a push is waiting, so the notification is normal, not critical, and the operator opens the connection with `ssh -T git@github.com` only when a push waits (the reply that reports it says so).
- **How the notification reaches the desktop from inside `tmux`:** `notify-send` talks to the desktop over the user's D-Bus session bus, named by `DBUS_SESSION_BUS_ADDRESS`. `tmux` gives its panes the environment of the shell that started the `tmux` server ("When the server is started, tmux copies the environment into the global environment", `tmux(1)`), so a server started from the desktop's terminal passes it on; when it is missing, the console names the session bus at `/run/user/<uid>/bus` (`$XDG_RUNTIME_DIR/bus`).
- **The console has its own `tmux` server:** every `tmux` command the script runs goes to the socket `rl-console` (`tmux -L rl-console`) (the socket name is pending the operator; see the [naming standard](../../standards/naming.md#the-workstation)), so none of its options reach the operator's other `tmux` sessions, and `~/.tmux.conf` is left alone. For the same reason `tmux ls` does not list the console, and `tmux -L rl-console ls` does; every command in this guide that addresses the session carries `-L rl-console`. On that server the script sets vi keys only, the operator's rule (decision log, 2027-01-01): `mode-keys vi` and `status-keys vi`, and in copy mode `v` to begin a selection, `y` to copy it to the desktop's clipboard through `wl-copy`, `Ctrl+v` for a rectangle, and a mouse drag that copies through `wl-copy` too. The server option `copy-command` is set to `wl-copy` as well, so `Enter` in copy mode, whose default binding in `copy-mode-vi` is `copy-pipe-and-cancel` with no command of its own, and any other copy that names no command, also reach the clipboard ("If no command is given, the copy-command option is used", `tmux(1)`). `tmux`'s own `set-clipboard` is off, since GNOME Terminal ignores the escape sequence (OSC 52) it uses, as the console's second test run showed on January 1, 2027.
- **Panes 2 to 4 take no typing:** the script disables their input (`select-pane -d`), so keys typed while one of them is active go nowhere, rather than into its program; copy mode still works in them. Pane 1, Claude Code, and pane 5, which scrolls with its own keys and the mouse wheel, take input.
- **The other settings stay on this session:** mouse mode, the pane titles on the top borders, and `remain-on-exit failed` (a pane whose command fails stays open with its error) are set on `rl-console` only, and `remain-on-exit on` on pane 5 alone, so quitting it with `q` leaves the pane to be started again.
- **The script** is [`scripts/workstation/rl-console.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/rl-console.sh); `--help` lists its options (`--no-attach`, `--dry-run`, `--test`, `--new`, `--resume`, `--any-branch`, `-C` or `--repo`, `--no-color` and `--verbose`). It checks that `tmux` and `claude` are on the `PATH` before it builds anything, since pane 1 is the session's first pane and a pane whose command fails at once would end the session.
- **The layout comes back after a reboot or a killed session:** each build saves pane 1's Claude Code session ID for the next build of the same kind: a normal build's in `~/.local/state/russetleaf/console-resume`, a `--test` build's in `~/.local/state/russetleaf/console-resume-test`. The two are kept apart, so a `--test` build never replaces the coordinator's saved session, a normal build never resumes a trial conversation, and a `--test` build never resumes the coordinator's conversation with `RL_CONSOLE_TEST=1`. When no `rl-console` session exists, an ID of the same kind is saved and its transcript is still in Claude Code's project folder (`~/.claude/projects/<clone path, each character other than a letter or digit written as "-">/<id>.jsonl`; Claude Code removes transcripts after 30 days by default), the script asks `Resume the last console's Claude Code session <id>? [Y/n]`. `Enter` or `y` rebuilds the five panes with `claude --resume <id>` in pane 1 and pane 2 following the same ID; `n` starts a new session. Without a terminal to ask on, the default, resume, is taken. `--new` starts a new session without asking, and `--resume` resumes without asking, exiting with code 66 when there is nothing to resume. By Claude Code's CLI reference, `--resume` resumes "a specific session by ID or name", and the ID stays the same, since only `--fork-session` would "create a new session ID instead of reusing the original"; `--settings` and `--disallowedTools` are passed again, since Claude Code's sessions page lists both among the flags to pass again "because Claude Code doesn't restore them". The resumed session restores the permission mode the session was in ("Claude Code restores the permission mode the session was in", for `claude --resume <session-id>` from a terminal, with the exceptions the sessions page lists, such as `bypassPermissions`) and its session-scoped scheduled tasks ("Session-scoped scheduled tasks: restored, with exceptions"), so a one-shot resume job scheduled with `CronCreate` before the console ended can fire in the resumed session (not in a `--test` build, whose scheduler is off). It does not restore its background shells and monitors ("Background Bash and monitor tasks aren't restored", the sessions page). The ID saved is the one the console was built with, so after `/clear` in pane 1 (a new session), the next resume returns to the conversation before the `/clear`. Claude Code writes a session's transcript only once the session has a message, so after a build whose session got no message (such as `--new` followed by ending the console at once), the saved ID has no transcript, and the next `rl-console` starts a new session without asking.
- **`--test` starts a trial session that cannot take over background work:** pane 1's Claude Code gets `--disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor`, so it cannot start a subagent, a monitor or a scheduled task, since by Claude Code's CLI reference "A bare tool name removes the matching tools from Claude's context", and `CLAUDE_CODE_DISABLE_CRON=1`, which, by Claude Code's scheduled-tasks page, disables "the scheduler entirely", and `RL_CONSOLE_TEST=1`, which marks the trial session for the hooks (the quiet-interface spec, `docs/specs/phase-1/quiet-interface.md`, "Contract with the console"). The hooks skip the coordinator's duties only when the variable is set and the session is the one this build started with `--test` (the quiet-interface spec's decision 6, answered B on 2027-01-02, built on the hooks' branch, pull request #1222). Every build, of either kind, saves pane 1's session ID and, on a second line, `test=1` for a `--test` build or `test=0` otherwise, in `~/.local/state/russetleaf/console-session`, for the hooks; every project hook, the guard hook included, still runs.
- **Both builds mark pane 1 as the console's session:** pane 1's Claude Code gets `RL_CONSOLE=1` in its environment, in a normal build and a `--test` build alike, and no other pane does. The hooks leave the Open items, background and Pace lines out of pane 1's replies, since pane 3 shows them, only when the variable is set and the session ID matches the first line of `console-session` (the quiet-interface spec's decision 9, answered C on 2027-01-02, built on the hooks' branch, pull request #1222). A coding agent can write that file but cannot set a variable for a Claude Code session already running, since "A hook process inherits the parent environment" (Claude Code's hooks reference), so a forged file alone changes nothing; the residual risk is R48 in the [risk register](../../security/risk-register.md). A session resumed outside the console has no such variable and keeps every line.
- **Pane 1 reaches the other four clones:** in both builds, new or resumed, pane 1's Claude Code gets `--add-dir` for `~/GitHub/russetleaf-gitops`, `~/GitHub/russetleaf-infra`, `~/GitHub/russetleaf-wordpress` and `~/GitHub/russetleaf-llm-summarizer`, so the coordinator can `cd` into one of them and merge a non-production pull request there with `rl-agent-gh pr merge <n> --squash`, since `rl-agent-gh` acts only on the repository of the clone it runs in and refuses `-R` (decision log, 2027-01-02, "Coordinator reach to the other four clones: A"). Claude Code's [permissions page](https://code.claude.com/docs/en/permissions) gives the flag as the way to add a folder at startup ("During startup: use `--add-dir <path>` CLI argument") and says "Files in additional directories follow the same permission rules as the original working directory". It adds folder reach only: `rl-agent-gh`, its tokens for one repository and the merge gate are unchanged. Claude Code stops at startup on an `--add-dir` path that is not a directory, so the script leaves out a clone that is missing, with a warning naming it.

## What to have ready

Part 1 checks each of these:

- The workstation set up with `setup-ubuntu.sh`, which installs `tmux`, `procps` (for `watch`), `python3` and Claude Code ([workstation setup](../plan.md#1-run-the-setup-script)).
- The clone of `russetleaf-docs` at `~/GitHub/russetleaf-docs`, on `main` and up to date with `origin/main`.
- The quiet-interface hooks installed in the clone: `tools/claude_tasks_hook.py`, run by the clone's `.claude/settings.json` on `Stop` and `SubagentStop`, which writes `background-tasks.json` for pane 4.
- Claude Code signed in.
- A terminal window at least 160 columns wide, maximized, so the five panes have room.

## Part 1: Check the state

1. Check the tools:

    ```bash
    tmux -V
    command -v claude watch python3
    claude auth status --text
    ```

    **Expected:** `tmux 3.4` (or later); three paths, one for each of `claude`, `watch` and `python3`; and the sign-in status naming the account, with no error. `claude auth status` exits with code 1 when Claude Code is not signed in: sign in with `claude auth login` first.

2. Check the clone:

    ```bash
    git -C ~/GitHub/russetleaf-docs fetch origin
    git -C ~/GitHub/russetleaf-docs status --short --branch
    test -f ~/GitHub/russetleaf-docs/tools/claude_console.py && echo "console tool found"
    grep -q claude_tasks_hook.py ~/GitHub/russetleaf-docs/.claude/settings.json && echo "tasks hook installed"
    ```

    **Expected:** the status is one line, `## main...origin/main`, with no `[ahead <n>]` or `[behind <n>]` after it and no file listed below it, then `console tool found` and `tasks hook installed`. If the status says `behind`, run `git -C ~/GitHub/russetleaf-docs pull --ff-only` first, then run the step again. If it names another branch, says `ahead` or lists files, the clone holds work that is not on `main`, possibly a coding agent's: do not open the console; find out whose work it is and have it committed to its own branch or removed, then run the step again. If `tasks hook installed` is missing, the clone does not have the quiet-interface hooks: the console still opens, but pane 4 shows `no data yet`.

3. Check the terminal's width and that the session does not exist yet:

    ```bash
    stty size
    tmux -L rl-console has-session -t =rl-console 2>/dev/null && echo "rl-console exists" || echo "no rl-console session"
    ```

    **Expected:** two numbers, the terminal's rows then its columns, the columns at least `160`, and `no rl-console session`. If the columns are fewer, maximize the terminal window and run the step again. If it says `rl-console exists`, Part 2 attaches to it instead of building it, and Part 3 still applies.

4. Preview the `tmux` commands without running them:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh --dry-run --no-attach
    ```

    **Expected:** a line `==> Building the tmux session rl-console`, then lines that each start with `tmux -L rl-console`: one `new-session` whose command starts `env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 claude --session-id <id> --settings \{\"viewMode\":\"focus\"\}` and ends with four `--add-dir` flags, one each for `~/GitHub/russetleaf-gitops`, `~/GitHub/russetleaf-infra`, `~/GitHub/russetleaf-wordpress` and `~/GitHub/russetleaf-llm-summarizer` written out in full (a clone that is missing is left out, after a line `warning: No clone at <path>; Claude Code is started without it`), `set-option -g mode-keys vi`, `set-option -g status-keys vi`, `set-option -s set-clipboard off`, `set-option -s copy-command wl-copy`, four `bind-key -T copy-mode-vi` lines (`v`, `y`, `C-v` and `MouseDragEnd1Pane`, the `y` and drag lines ending `copy-pipe-and-cancel wl-copy`), the `set-option` lines for the window, four `split-window`, one `set-option -p -t %items remain-on-exit on`, the title lines (`select-pane -T` and `set-option -p ... @rl_title`), three `select-pane -d` (for `%conversation`, `%decisions` and `%agents`), one `new-window` named `shell`, one `select-window -t =rl-console:work` and one `select-pane -t %claude`; then the line `Session rl-console built (Claude Code session <id>, new).` Nothing is created, and no session ID is saved; a dry run asks no question and previews a resume only with `--resume`. With `--test` added, the `new-session` command starts `env CLAUDE_CODE_NO_FLICKER=1 RL_CONSOLE=1 CLAUDE_CODE_DISABLE_CRON=1 RL_CONSOLE_TEST=1 claude` and ends, after the `--add-dir` flags, with `--disallowedTools Agent CronCreate ScheduleWakeup RemoteTrigger Monitor`.

## Part 2: Open the console

1. Open the console with a new Claude Code session (`--new` skips the question about resuming an earlier console's session, which Part 3, step 13, shows):

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh --new
    ```

    **Expected:** the terminal shows the `tmux` session with five panes and their titles on the top borders: `1 claude` and `2 conversation` on top, `3 decisions, approvals and pace`, `4 agents` and `5 open items` on the bottom. Pane 1 is active and shows Claude Code's prompt at the bottom of the pane. Pane 2 shows `no data yet: waiting for` and the transcript's path until Claude Code writes the session's transcript, then `== session <id> ==` (either may show at first). Pane 3 shows a `Pace:` line and a `Waiting approvals:` line at its top, then a `Decisions:` line and the ranked items. Pane 4 shows `Background work: no data yet` until Claude Code's first reply in this session or another, since `tools/claude_tasks_hook.py` writes `background-tasks.json` when a session or an agent stops; then `Background work:` with the tasks. Pane 5 shows the top of `open-items.md` with a status line at its bottom that starts `q quits · prefix+z zooms`; the status line is cut to the pane's width, and the rest of it (the lines in view, the keys, the file's name and the time it was reloaded) shows when the pane is zoomed.

2. In pane 1, check the renderer: type `/tui` and press `Enter`.

    **Expected:** Claude Code prints `Current renderer: fullscreen. Usage: /tui <classic|fullscreen>` (the text seen on the console's first run, on December 31, 2026). If it names the classic renderer, see [If something goes wrong](#if-something-goes-wrong).

3. In pane 1, send a first message that makes one tool call, such as *How many files does the tools folder hold?*

    **Expected:** pane 1 shows the prompt, one summary line for the tool call and the reply (focus view); pane 2 shows `== session <id> ==`, then the message under a heading `── <time> operator` and the reply under `── <time> reply`, without the tool call.

## Part 3: Use the console

1. Zoom pane 5 to the full window: click pane 5 (or press `Ctrl+b`, then an arrow key, until it is active), then press `Ctrl+b`, then `z`.

    **Expected:** pane 5 fills the window, and the window's name in the status bar at the bottom ends with `Z`. Press `Ctrl+b`, then `z`, again.

    **Expected:** the five panes are back in their layout.

2. Scroll pane 5: with pane 5 active, press `G`, then `g`, then `Page Down`, or turn the mouse wheel over it.

    **Expected:** the view moves to the end, back to the top, and down one page; the status line at the bottom shows the lines in view. A change to `open-items.md` reloads the pane within a second without moving the view.

3. Scroll pane 2: turn the mouse wheel over it, or select it and press `Ctrl+b`, then `[` (copy mode), and press `Page Up`, `Ctrl+u` or `k` (the `vi` motions move the cursor first and scroll only at the pane's edge).

    **Expected:** the earlier messages scroll into view, and a marker such as `[16/35]` shows at the pane's top right: `tmux`'s copy-mode position indicator, where the first number is how many lines the view is above the newest line and the second is how many lines of history the pane holds (`[%u/%u]` built from the scroll offset and the history size in `window-copy.c` of `tmux` 3.4); `[0/35]` is the bottom. Leave copy mode with `q`; with `vi` keys, `Escape` clears the selection and stays in copy mode.

    **Expected:** the pane shows the newest lines again, and new messages as they arrive.

4. Use Claude Code's own `Ctrl+B` (run a command in the background) in pane 1: press `Ctrl+b` twice, since `Ctrl+b` is also the prefix key of `tmux` (Claude Code's interactive-mode page: "Tmux users must press `Ctrl+B` twice due to tmux's prefix key.").

    **Expected:** Claude Code moves the running command to the background, as outside `tmux`.

5. Copy text out of pane 1 to the desktop's clipboard: in pane 1, click and drag over a few words of a reply, and release the mouse button.

    **Expected:** the words are highlighted and Claude Code shows a short notice naming how it copied them. In fullscreen rendering, Claude Code handles the selection itself, and "Selected text copies to your clipboard automatically on mouse release": on Linux it runs "`wl-copy` on Wayland" (installed by `setup-ubuntu.sh` with `wl-clipboard`), and "Inside tmux it also writes to the tmux paste buffer" (Claude Code's fullscreen page). Open a text editor or the browser's address bar and press `Ctrl+V`.

    **Expected:** the words appear there.

6. Copy text out of another pane, such as pane 2, with `tmux`'s copy mode and `vi` keys, the only keys the
    console sets: select pane 2, press `Ctrl+b`, then `[` (release `Ctrl` before `[`: `Ctrl+[` sends `Escape`
    instead), move to the start of the text with the `vi` motions (`h`, `j`, `k`, `l`, `w`, `b`, `0`, `$`,
    `Ctrl+u`, `Ctrl+d`), press `v` to begin the selection, move to its end (`$` for the end of the line, or any
    motion), and press `y`.

    **Expected:** copy mode ends, and `Ctrl+V` in a text editor pastes the text: `y` runs `copy-pipe-and-cancel`
    with `wl-copy`, which puts the selection on the desktop's clipboard. `Enter` copies the same way, since the
    console sets `tmux`'s `copy-command` to `wl-copy`. `Ctrl+v` in copy mode switches to a rectangle selection,
    `Escape` clears the selection, and `q` leaves copy mode without copying. Dragging over text with the mouse
    in panes 2 to 4 copies it the same way when the button is released.

7. Paste into pane 1: copy a line of text from a browser or editor, click in pane 1's prompt, and press
    `Ctrl+Shift+V`.

    **Expected:** the text appears in Claude Code's prompt, not yet sent. Panes 2 to 4 take no typing, so a paste
    or keys typed there go nowhere.

8. Check that a notification reaches the desktop from inside `tmux`: press `Ctrl+b`, then `n`, to go to the window `shell`, and run:

    ```bash
    python3 tools/claude_console.py notify --test
    ```

    **Expected:** the line `Test notification sent.`, and a desktop notification titled `RussetLeaf: console notifications work`. If it says the notification could not be sent, see [If something goes wrong](#if-something-goes-wrong). Press `Ctrl+b`, then `n`, again.

    **Expected:** the window `work` is back, with its five panes.

9. Detach, leaving the console running: press `Ctrl+b`, then `d`.

    **Expected:** the shell the console was opened from comes back, with the line `[detached (from session rl-console)]`. Run the script again to attach:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh
    ```

    **Expected:** the line `Session rl-console exists; attaching.`, then the five panes as they were, with Claude Code still running in pane 1.

10. Start pane 5 again after quitting it with `q` (or `Ctrl+C`): select pane 5, press `Ctrl+b`, then `:`, type `respawn-pane` and press `Enter`.

    **Expected:** before the step, pane 5 shows `Pane is dead` with status 0; after it, the open-items list is back at its top.

11. After `/clear` or a restart of Claude Code in pane 1, point pane 2 at the newest transcript: select pane 2, press `Ctrl+b`, then `:`, type `respawn-pane -k python3 tools/claude_console.py conversation --follow` and press `Enter`.

    **Expected:** pane 2 starts again and shows `== session <id> ==` for the newest transcript of the clone; it then looks for a newer transcript every 10 seconds.

12. End the console: in pane 1, type `/exit` and press `Enter`.

    **Expected:** Claude Code exits and pane 1 closes; the other four panes keep the session open, so the terminal stays in `tmux`. Press `Ctrl+b`, then `d`, to detach.

    **Expected:** the shell the console was opened from comes back with the line `[detached (from session rl-console)]`. In that shell, run:

    ```bash
    tmux -L rl-console kill-session -t =rl-console
    tmux -L rl-console has-session -t =rl-console 2>/dev/null && echo "rl-console exists" || echo "no rl-console session"
    ```

    **Expected:** no output from the first command, and `no rl-console session` from the second.

13. Bring the console back with its conversation, as after a reboot:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh
    ```

    **Expected:** the question `Resume the last console's Claude Code session <id>? [Y/n]`, with the ID of the session from Part 2. Press `Enter`.

    **Expected:** the line `==> Building the tmux session rl-console`, then the five panes in their layout; pane 1 shows the conversation from Part 2 (Claude Code may first show a "Resume this conversation?" dialog for a long conversation after a break: choose **Resume**), and pane 2 shows `== session <id> ==` with the same ID and the messages from Part 2. End the console again as in step 12.

## Daily use

Once Parts 1 to 3 are done, the console is used this way. `setup-ubuntu.sh` installs the short command `rl-console`, which takes the same options as the script: a copy of `scripts/workstation/rl-console.sh` at `~/.local/bin/rl-console` (mode 0555), with its library, `scripts/lib/common.sh`, at `~/.local/lib/rl-console/common.sh` (mode 0444, in a folder left at mode 0555), outside every clone, as `rl-agent-push` and `rl-agent-gh` are installed (quiet-interface decision 7, answered D on January 1, 2027). The script counts as installed only when it is installed in `~/.local/bin`: its folder, with links resolved, is `~/.local/bin` (quiet-interface decision 8, answered A on January 2, 2027). The installed command loads only that library; when it is missing, `rl-console` stops with exit code 78 and asks for the setup script to be run again. Any other copy, such as `scripts/workstation/rl-console.sh` in Parts 1 to 3, is a clone's and loads `../lib/common.sh` beside its own folder, the clone's `scripts/lib/common.sh`, stopping with exit code 78 when that is missing, never falling back to the installed library (the same decision 8). `--help` works without the library. A change merged to the launcher reaches the workstation at the next run of the setup script.

- **The clone is checked each time a console is built:** the rest of what the console starts, `tools/claude_console.py` in panes 2 to 5 and the hooks Claude Code runs in pane 1, comes from the clone's checkout, which no installed copy covers. Before it builds a new session, `rl-console` checks that the clone is on `main`, that `git status --porcelain` shows no staged, unstaged or untracked changes (untracked files count, since an untracked module such as `tools/json.py` would be imported by `tools/claude_console.py`), and that it is not behind the `origin/main` it last fetched (it fetches nothing). Otherwise it names what it found, with the first 10 lines of `git status --porcelain`, and asks `Open the console on <branch> anyway? [y/N]`: `Enter` or `n` stops with exit code 65, and `y` opens it. Without a terminal to ask on, it refuses. `--any-branch` skips the check, for the operator's own trials. Attaching to a running console skips this check of the clone: it checks only that the library loads (exit code 78 otherwise), that `tmux` and `claude` are on the `PATH` (exit code 69 otherwise) and that the clone holds `tools/claude_console.py` (exit code 78 otherwise), then attaches to the session as it was built.
- **Fetch first to see new commits:** the check compares with the last fetch, so run `git -C ~/GitHub/russetleaf-docs fetch origin` before `rl-console` to be told about commits merged since.

### Install the short command

1. With the clone on `main` and up to date (Part 1, step 2), since the setup script installs the launcher from the clone it runs from, rerun the setup script, which installs `rl-console` with the rest of the workstation's setup (it uses `sudo`, and also upgrades the packages it installs when newer versions exist). First give `sudo` its credentials, in a block of its own, since it prompts: before step 4 of the [workstation YubiKey setup guide](workstation-yubikey.md#part-2-sudo-with-a-yubikey-and-the-password)'s Part 2, `sudo` asks only `[sudo] password for <user>`; from that step on, it asks for a YubiKey touch first (the key blinks and the terminal shows "Please touch the device."; no PIN), then `[sudo] password for <user>`. The password is the workstation login password, from the Bitwarden item `rl-onprem-ws01 - login`:

    ```bash
    sudo true
    ```

    **Expected:** after the prompts, no output. `sudo` then keeps its timestamp for 15 minutes, so the setup script in the next block does not prompt again. Then run the setup script and check the command:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/setup-ubuntu.sh
    command -v rl-console
    stat -c '%a %F %n' ~/.local/bin/rl-console ~/.local/lib/rl-console ~/.local/lib/rl-console/common.sh
    cmp ~/.local/bin/rl-console ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh && echo "launcher matches the clone"
    ```

    **Expected:** the setup script ends without an error, with a line `==> rl-console (<home>/.local/bin/rl-console, <home>/.local/lib/rl-console)` among its steps; then `command -v` prints `<home>/.local/bin/rl-console`, `stat` prints `555 regular file <home>/.local/bin/rl-console`, `555 directory <home>/.local/lib/rl-console` and `444 regular file <home>/.local/lib/rl-console/common.sh`, and the last line is `launcher matches the clone`. A link left from an earlier install is replaced by the copy; if the setup script warns that `rl-console` "exists and is neither a link nor an installed rl-console", a file of another origin is at that path: move it away and run the step again. If `command -v` prints nothing, `~/.local/bin` is not on the `PATH` of this shell: open a new terminal, since Ubuntu's `~/.profile` adds `$HOME/.local/bin` to the `PATH` when the folder exists, and run the check again.

### Every day

- **Start:** run `rl-console`. It attaches to the console when it runs; when it does not (after a reboot or `tmux -L rl-console kill-session -t =rl-console`), it asks whether to resume the last console's Claude Code session: press `Enter` to resume it with its layout, or `n` for a new session.
- **Zoom first:** select a pane by clicking it, then press `Ctrl+b`, then `z`, to give it the whole window; the same keys bring back the five panes. Most reading and typing is done zoomed: pane 1 zoomed to talk to Claude Code, pane 5 zoomed to read the open items, pane 2 zoomed to read the conversation.
- **Read:** scroll pane 1 with the mouse wheel or `Page Up` and `Page Down`; pane 2 with the wheel or copy mode (`Ctrl+b`, then `[`, then the `vi` motions; the `[n/m]` marker at the top right is the position, `q` leaves); pane 5 with the wheel, `j`, `k`, `g` and `G`. Pane 4 lists the agents, those marked `NEEDS YOU` and `ERROR` first. Panes 2 to 4 take no typing.
- **Notifications:** while pane 1 is not on screen (another pane active, the window `shell` current, or the terminal detached), a desktop notification announces a usage stop, a closed SSH connection, a new first decision or an agent that needs the operator.
- **Copy:** in pane 1, drag to select, and the text is on the desktop's clipboard when the button is released.
  In any other pane, use copy mode with `vi` keys (Part 3, step 6): `Ctrl+b`, then `[` (not `Ctrl+[`, which
  sends `Escape`), move with the motions, `v` to begin, `$` or any motion to extend, `y` or `Enter` to copy
  to the clipboard, `Ctrl+v` for a rectangle, `q` to leave; or drag over the text in panes 2 to 4.
- **Paste:** `Ctrl+Shift+V` in pane 1's prompt.
- **Larger text:** `Ctrl++` and `Ctrl+-` change the text size of one GNOME Terminal window, and `Ctrl+0` restores it. For every new window, set the size in the profile: open the menu button at the top right of GNOME Terminal, select **Preferences**, select the profile under **Profiles**, select **Text**, select **Custom font**, click the button next to it and set the size (GNOME Terminal's help, Change font and style). `tmux` cannot change the terminal's font, so a zoomed pane keeps the window's size of text (improvement I1-241, pending the operator).
- **Detach:** `Ctrl+b`, then `d`; the console keeps running, and `rl-console` attaches again.
- **End:** `/exit` in pane 1, `Ctrl+b`, then `d`, then `tmux -L rl-console kill-session -t =rl-console` (Part 3, step 12).
- **List the console:** `tmux -L rl-console ls`; plain `tmux ls` lists only the default server's sessions.

## If something goes wrong

| Symptom | Cause and fix |
| :- | :- |
| `rl-console.sh` exits with code 69 | `tmux` is not installed, or `claude` is not on the `PATH` (the message says which): run `setup-ubuntu.sh` again, or open a new terminal if Claude Code was just installed |
| `rl-console` exits with code 65 | The clone is not on `main`, has staged, unstaged or untracked changes, or is behind `origin/main` (the lines above the exit name which, with the changed files), and the question was answered no or there was no terminal to ask on. Bring the clone to `main` with `git -C ~/GitHub/russetleaf-docs status --short --branch` showing only `## main...origin/main`, or, for a trial on purpose, run `rl-console --any-branch` |
| `rl-console` exits with code 78 | The message says which of three causes it is. `error: <repo> has no tools/claude_console.py; give the russetleaf-docs clone with --repo`: update the clone to `main`, or give the clone's path with `--repo <path>`. `error: ~/.local/lib/rl-console/common.sh is missing; run scripts/workstation/setup-ubuntu.sh again from the russetleaf-docs clone to install it`: the installed command has no library; run `setup-ubuntu.sh` again from the clone ([Install the short command](#install-the-short-command)). `error: <folder>/lib/common.sh is missing; run rl-console as installed in ~/.local/bin by scripts/workstation/setup-ubuntu.sh, or as scripts/workstation/rl-console.sh in a russetleaf-docs clone`: a copy of the script outside `~/.local/bin` and outside a clone's `scripts/workstation` was run; run `rl-console` or the clone's script instead. `--help` still works in the last two cases |
| A pane shows `Pane is dead` with an exit status | Its command failed (any status but 0), or pane 5 was quit (status 0); the error stays above that line. Select the pane, press `Ctrl+b`, then `:`, and run `respawn-pane` to start it again once the cause is fixed |
| `/tui` names the classic renderer | `CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1` or `CLAUDE_CODE_NO_FLICKER=0` set in the shell starts the classic renderer even with `CLAUDE_CODE_NO_FLICKER=1` (the first row of the fullscreen page's table): unset it, end the console and open it again. In screen reader mode, Claude Code always uses the classic renderer ("In screen reader mode, Claude Code always uses the classic renderer", the fullscreen page) |
| More flicker in pane 1 than outside `tmux` | Releases of `tmux` through the 3.6 series do not implement synchronized output, as Claude Code's fullscreen page says; Ubuntu 24.04 ships `tmux` 3.4 |
| Pane 4 stays at `no data yet` | `background-tasks.json` is written only by `tools/claude_tasks_hook.py`, at the next stop of a session or an agent, after Claude Code's first reply. If the file is still missing after a reply, check that the hook is installed (Part 1, step 2), and that `~/.local/state/russetleaf/background-tasks.json` exists with `ls -la ~/.local/state/russetleaf/` |
| `notify --test` says the notification could not be sent, or pane 4's last line starts `Notifications:` | `notify-send` is missing or cannot reach the desktop's session bus. Check `command -v notify-send` (the package `libnotify-bin`, which `setup-ubuntu.sh` installs) and, in the window `shell`, `echo "${DBUS_SESSION_BUS_ADDRESS}"`, which names `unix:path=/run/user/<uid>/bus` on Ubuntu's desktop; if it names another address, the console's `tmux` server was started outside the desktop session: end the console, run `tmux -L rl-console kill-server` (the console's own server, which holds no other session), and open the console again from the desktop's terminal |
| Keys typed in pane 2, 3 or 4 do nothing | By design: the script disables those panes' input (`select-pane -d`). Select pane 1 to type; copy mode (`Ctrl+b`, then `[`) still works in them |
| `y` in copy mode copies nothing to the clipboard | `wl-copy` is missing (the package `wl-clipboard`, which `setup-ubuntu.sh` installs), or the console's `tmux` server has no `WAYLAND_DISPLAY`, when it was started outside the desktop session: check `tmux -L rl-console show-environment -g WAYLAND_DISPLAY`, then end the console, run `tmux -L rl-console kill-server` and open it again from the desktop's terminal |
| `tmux ls` does not list the console | By design: the console runs on its own server; `tmux -L rl-console ls` lists it |
| `rl-console.sh --resume` exits with code 66 | No session ID of the same kind is saved (`~/.local/state/russetleaf/console-resume` for a normal build, `console-resume-test` beside it for a `--test` build, since neither kind resumes the other's session), or Claude Code no longer holds its transcript (removed after 30 days by default, or never written, when the session got no message): run the script without `--resume` for a new session |
| Pane 1 shows `No conversation found with session ID` after a resume | The transcript was removed between the script's check and Claude Code's start: end the console and run the script with `--new` |
| No notification arrives for an event | Pane 1 was on screen when it happened, so it was not sent (by design), or the event was seen before; `~/.local/state/russetleaf/console-notified.json` holds what was seen |

## References

- Anthropic: ["CLI reference"](https://code.claude.com/docs/en/cli-reference), checked 2026-12-31
- Anthropic: ["Error reference"](https://code.claude.com/docs/en/errors), the command-line errors, checked 2026-12-31
- Anthropic: ["Fullscreen rendering"](https://code.claude.com/docs/en/fullscreen), checked 2026-12-31
- Anthropic: ["Hooks reference"](https://code.claude.com/docs/en/hooks), checked 2026-12-31
- Anthropic: ["Interactive mode"](https://code.claude.com/docs/en/interactive-mode), checked 2026-12-31
- Anthropic: ["Manage sessions"](https://code.claude.com/docs/en/sessions), resuming a session and the flags to pass again, checked 2026-12-31
- Anthropic: ["Settings reference"](https://code.claude.com/docs/en/settings-reference), checked 2026-12-31
- The `tmux` project: the manual page `tmux(1)` of `tmux` 3.4, as Ubuntu 24.04 installs it (`man tmux`), checked 2026-12-31
- Kiro: ["kmux and themes"](https://kiro.dev/blog/kmux-and-themes/), the alerts that skip work already on screen, checked 2026-12-31
- The `libnotify` project: the manual page `notify-send(1)`, as Ubuntu 24.04 installs it (`man notify-send`), checked 2026-12-31
- OpenSSH: the manual page `ssh(1)`, the `-O` option, as Ubuntu 24.04 installs it (`man ssh`), checked 2026-12-31
- procps-ng: the manual page `watch(1)` of `watch` 4.0.4, the `-c` option, which interprets "ANSI color and style sequences" (`man watch`), checked 2026-12-31
