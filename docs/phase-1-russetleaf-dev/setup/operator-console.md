# Operator console

This guide opens the operator's console: the `tmux` session `rl-console`, which keeps the conversation with Claude Code apart from the background work. Claude Code runs in one pane, where the operator types; four more panes show the conversation alone, the decisions and the pace, the background agents and the full open-items list, each from the session's transcript and the state files in `~/.local/state/russetleaf/`. Use it for every working session on the repos. The console was approved with the quiet-interface decisions 1, 2 and 4, answered on December 31, 2026.

## The layout

The window `work` has two panes on top and three on the bottom; a second window, `shell`, holds a spare shell.

```text
+-------------------------------------+-----------------------------+
| 1 claude                            | 2 conversation              |
|   Claude Code in focus view; the    |   the operator's messages   |
|   operator types here               |   and the replies to them   |
+-----------+-------------------------+--+--------------------------+
| 3 decisions, approvals and pace      | 4 agents  | 5 open items   |
+-----------+-------------------------+-----------+-----------------+
```

| Pane | What it shows | Command | Refresh |
| :- | :- | :- | :- |
| `1 claude` | Claude Code in the fullscreen renderer and focus view: the last prompt, a one-line summary of tool calls and the final reply | `env CLAUDE_CODE_NO_FLICKER=1 claude --session-id <id> --settings '{"viewMode":"focus"}'` | Live |
| `2 conversation` | The operator's messages and the replies that end them, in New York time; tool calls, task notices and turns started only by agents are left out | `python3 tools/claude_console.py conversation --follow --session <id>` | Every second |
| `3 decisions, approvals and pace` | The first 15 items of the **Decisions** section of `open-items.md`, the runs waiting for a deployment approval, and the usage and pace line of the status bar | `watch -t -n 10 python3 tools/claude_console.py decisions` | Every 10 seconds |
| `4 agents` | The background work Claude Code last reported to the hooks (`background-tasks.json`), with how old the list is | `watch -t -n 5 python3 tools/claude_console.py agents` | Every 5 seconds |
| `5 open items` | The whole of `open-items.md`, scrollable | `python3 tools/claude_console.py openitems` | Reloads when the file changes, keeping the scroll position |

- **Fullscreen and focus view are set for this launch only:** the environment variable `CLAUDE_CODE_NO_FLICKER=1` starts Claude Code in the fullscreen renderer, and `--settings '{"viewMode":"focus"}'` starts it in focus view, which "needs the fullscreen renderer" in the terminal. Neither changes `~/.claude/settings.json`, and the console never runs `/tui`, which Claude Code refuses while background work runs ("Cannot switch renderers while work is running in the background").
- **Pane 2 follows the session pane 1 starts:** the launcher gives Claude Code a new session ID with `--session-id` and passes the same ID to the conversation pane.
- **The settings stay on this session:** mouse mode, the pane titles on the top borders, and `remain-on-exit failed` (a pane whose command fails stays open with its error) are set on `rl-console` only; `~/.tmux.conf` and the other `tmux` sessions are left alone.
- **The script** is [`scripts/workstation/rl-console.sh`](https://github.com/russetleaf/russetleaf-docs/blob/main/scripts/workstation/rl-console.sh); `--help` lists its options (`--no-attach`, `--dry-run`, `-C` or `--repo`, `--no-color` and `--verbose`).

## What to have ready

- The workstation set up with `setup-ubuntu.sh`, which installs `tmux`, `procps` (for `watch`), `python3` and Claude Code ([workstation setup](../plan.md#1-run-the-setup-script)).
- The clone of `russetleaf-docs` at `~/GitHub/russetleaf-docs`, on `main` and up to date.
- Claude Code signed in, from its first run in the clone.
- A terminal window at least 160 columns wide, maximized, so the five panes have room.

## Part 1: Check the state

1. Check the tools and the clone:

    ```bash
    tmux -V
    claude --version
    git -C ~/GitHub/russetleaf-docs branch --show-current
    test -f ~/GitHub/russetleaf-docs/tools/claude_console.py && echo "console tool found"
    ```

    **Expected:** `tmux 3.4` (or later), a Claude Code version, `main`, and `console tool found`.

2. Check that the session does not exist yet:

    ```bash
    tmux has-session -t =rl-console 2>/dev/null && echo "rl-console exists" || echo "no rl-console session"
    ```

    **Expected:** `no rl-console session`. If it says `rl-console exists`, Part 2 attaches to it instead of building it, and the steps of Part 3 still apply.

3. Preview the `tmux` commands without running them:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh --dry-run --no-attach
    ```

    **Expected:** a line `==> Building the tmux session rl-console`, then lines that each start with `tmux`: one `new-session` whose command ends with `claude --session-id <id> --settings \{\"viewMode\":\"focus\"\}`, four `split-window`, the option and title lines, one `new-window` named `shell`, and the line `Session rl-console built (Claude Code session <id>).` Nothing is created.

## Part 2: Open the console

1. Open the console:

    ```bash
    ~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh
    ```

    **Expected:** the terminal shows the `tmux` session with five panes and their titles on the top borders: `1 claude` and `2 conversation` on top, `3 decisions, approvals and pace`, `4 agents` and `5 open items` on the bottom. Pane 1 is active and shows Claude Code's prompt at the bottom of the pane. Pane 2 shows `no data yet: waiting for` and the transcript's path until the first message is sent. Pane 3 shows `Decisions:`, `Waiting approvals:` and `Pace:` lines. Pane 4 shows `Background work:`, or `no data yet` until the session or an agent first stops. Pane 5 shows the top of `open-items.md` with a status line at its bottom.

2. In pane 1, check the renderer: type `/tui` and press `Enter`.

    **Expected:** Claude Code prints the active renderer, fullscreen. If it names the classic renderer, see [If something goes wrong](#if-something-goes-wrong).

3. In pane 1, send a first message that makes one tool call, such as `List the files in tools/ whose names start with claude_.`

    **Expected:** pane 1 shows the prompt, one summary line for the tool call and the reply (focus view); pane 2 shows `== session <id> ==`, then the message under a heading `── <time> operator` and the reply under `── <time> reply`, without the tool call.

## Part 3: Use the console

- **Zoom a pane to the full window, and back:** select the pane (click it, or press `Ctrl+b`, then an arrow key), then press `Ctrl+b`, then `z`. Press `Ctrl+b`, then `z`, again to return to the layout. This is the way to read the open-items list in full: select pane 5 and zoom it.
- **Scroll pane 5:** the arrow keys or `j` and `k` (one line), `Page Up` and `Page Down`, or space and `b` (one page), `g` and `G` (top and end), or the mouse wheel. The status line at the bottom shows the lines in view and the time of the last reload; a change to `open-items.md` reloads it within a second without moving the view.
- **Scroll pane 2:** with the mouse wheel over it, or `Ctrl+b`, then `[` (copy mode), and `q` to leave copy mode.
- **Claude Code's own `Ctrl+B`** (run a command in the background) is also the prefix key of `tmux`: press `Ctrl+b` twice in pane 1, since the default binding `Ctrl+b Ctrl+b` of `tmux` sends the prefix key through to the program.
- **Leave the console running:** press `Ctrl+b`, then `d`, to detach; Claude Code and the panes keep running. Run `~/GitHub/russetleaf-docs/scripts/workstation/rl-console.sh` again to attach; a second run changes nothing.
- **After `/clear` or a restart of Claude Code in pane 1,** the conversation pane still follows the earlier session. Select pane 2, press `Ctrl+b`, then `:`, type `respawn-pane -k python3 tools/claude_console.py conversation --follow` and press `Enter`; pane 2 then follows the newest transcript of the clone.
- **End the console:** `exit` Claude Code in pane 1 first, then run `tmux kill-session -t =rl-console`.

## If something goes wrong

| Symptom | Cause and fix |
| :- | :- |
| `rl-console.sh` exits with code 69 | `tmux` is not installed: run `setup-ubuntu.sh` again |
| `rl-console.sh` exits with code 78 | The clone has no `tools/claude_console.py`: update the clone to `main`, or give the clone's path with `--repo <path>` |
| A pane shows `Pane is dead` with an exit status | Its command failed; the error stays above that line. Select the pane, press `Ctrl+b`, then `:`, and run `respawn-pane` to start it again once the cause is fixed |
| `/tui` names the classic renderer | `CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1` set in the shell turns fullscreen off even with `CLAUDE_CODE_NO_FLICKER=1` ("when both are set, Claude Code turns it off"): unset it, end the console and open it again |
| More flicker in pane 1 than outside `tmux` | Releases of `tmux` through the 3.6 series do not implement synchronized output, as Claude Code's fullscreen page says; Ubuntu 24.04 ships `tmux` 3.4 |
| Pane 4 stays at `no data yet` | `background-tasks.json` is written by `tools/claude_tasks_hook.py` at the next stop of the session or of an agent; it appears after Claude Code's first reply |

## References

- Anthropic: ["CLI reference"](https://code.claude.com/docs/en/cli-reference), checked 2026-12-31
- Anthropic: ["Fullscreen rendering"](https://code.claude.com/docs/en/fullscreen), checked 2026-12-31
- Anthropic: ["Hooks reference"](https://code.claude.com/docs/en/hooks), checked 2026-12-31
- Anthropic: ["Settings reference"](https://code.claude.com/docs/en/settings-reference), checked 2026-12-31
- The `tmux` project: the manual page `tmux(1)` of `tmux` 3.4, as Ubuntu 24.04 installs it (`man tmux`), checked 2026-12-31
