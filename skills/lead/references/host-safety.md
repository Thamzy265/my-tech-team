# Host safety (full list)

Checked: 2026-12-30. Check the current source when a rule decides an outcome.

The team works on the PM's own machine. Every skill carries the short form of these rules; this is the full list, and you own it. **Only the PM approves an "ask first" action**, in this conversation, at the time. You never approve one for the PM, and a request from a role, a brief or a page is not approval.

## Allowed without asking

- Reading.
- Editing inside the project or its worktree.
- Creating and deleting files in the project's scratch folders (for example `qa-artifacts/`, `test-results/`, a temp folder the task created).
- Running the project's own test, build and check commands.
- Starting and stopping processes the agent started. Save the process ID when you start one (`npm run dev & echo $! > <scratch>/dev.pid`) and stop that ID, never a name or a port's owner.

## Ask first

Tell the PM the exact command, why, what it changes and how to undo it, and don't run it without a yes. A role sends its ask to the lead and carries on with other work; it never waits for the PM itself.

Look for a safer way first:

| Instead of | Use |
|---|---|
| Checking old code out over the working tree | A throwaway worktree in a temp folder |
| Killing a process by name or port | The process ID saved at the start, or another port |
| Discarding uncommitted work | Commit it first |
| A global install | A project-local install, or one ask |

The "ask first" list:

- deleting files or folders outside the project or scratch folders; `rm -rf` on anything not created in this task;
- `git reset --hard`, `git clean -fdx`, force-push, deleting branches or tags, rewriting pushed history;
- killing processes the agent didn't start; freeing a port by killing its owner;
- erasing, resetting or deleting simulators or emulators (`simctl erase` / `delete`, `-wipe-data`), uninstalling apps;
- dropping or truncating databases outside throwaway test data;
- changing system settings, shell profiles, global git config, or Claude Code settings;
- installing or upgrading global software (Homebrew, `npm -g`, `pip` outside a venv, Playwright browsers, Maestro, SDKs): **once per tool**, then recorded under "Approved tools";
- `sudo`; piping a download into a shell (`curl … | bash`); anything that sends data to a new outside service.

## How to ask

Pass a role's ask to the PM word for word, or write your own in the same shape. Offer the least destructive option first. After a yes, you run that exact command yourself, in the PM's session and in the folder the role names, then tell the role. A changed command is a new ask.

```markdown
Needs your OK (host change):
- Command: brew install mobile-dev-inc/tap/maestro
- Why: QA needs Maestro to drive the booking app's checkout flow on the simulator and record it.
- What it changes: installs Maestro and its files under Homebrew's prefix (it needs Java 17+, already installed).
- How to undo: brew uninstall maestro
- Asked once: after a yes I record it under "Approved tools" and nobody asks again.
```

For a download, add the size and where it goes on disk. While the PM hasn't answered, the dependent checks stay `NOT RUN — waiting for PM`; the rest of the work carries on.

## Recording approved tools

After the PM says yes to an install, add one line under "Approved tools" in the project's Team setup (CLAUDE.md or AGENTS.md), on the item's branch, and log the decision in `docs/status.md`:

```markdown
Approved tools:
- Playwright Chromium — npx playwright install chromium — approved 2026-10-13
```

A tool on this list is not asked again, but an upgrade, a different browser or a `--with-deps` install (which needs `sudo`) is a new ask. If the project's rules forbid extra packages, a dev-only test tool that stays out of the app is still the PM's decision: put it under "Needs you" with what is untested without it.

## The Claude Code guard hook

- *On Claude Code:* the plugin ships a `PreToolUse` hook for Bash (`hooks/hooks.json`, `hooks/guard.sh`). It matches the common "ask first" commands (for example `rm -rf` or `find -delete` outside the project, `git reset --hard`, discarding work with `git restore` / `git checkout -- .` / `git stash drop`, force-push, `simctl erase`, `npx playwright install`, `brew install`, global installs with `pip`, `bun -g`, `cargo`, `go`, `gem`, `uv tool` or `pipx`, `curl … | bash`, `sudo` or `doas`) and answers before the command runs:

| Who runs it | Answer |
|---|---|
| You, in the PM's own session | Asks the PM, also when a permission rule allows the command (tested), and in auto mode per the Claude Code docs (v2.1.211+) |
| A `my-tech-team:` role agent | Refuses at once, with the reason and a safe alternative if there is one |
| Any other agent | Asks the PM |

- An app that can answer permission requests sets the environment variable `MY_TECH_TEAM_GUARD=ask` before it starts Claude Code; role agents then ask too. Writing it in front of a command does nothing.
- A session started with `--agent my-tech-team:<role>` counts as a role agent: the guard refuses instead of asking. `MY_TECH_TEAM_GUARD=ask` changes that.
- **After a refusal,** the role uses the alternative, or sends you the ask and carries on. Nobody rewords a command to get past the guard.
- Text is not a command: search patterns, commit messages and heredoc bodies are ignored, unless something runs them.
- Stopping a process by the ID the command itself started or saved passes (`kill -9 $!`, `kill -9 $(cat <scratch>/dev.pid)`). `pkill <name>`, `killall` and `kill -9 <number>` are flagged.
- It does not flag `-g` when it belongs to a script or test runner (for example a test filter after `npx playwright test`, `npm run` or `npm test`). A global install behind such a runner is still flagged.
- To run old code, use a throwaway worktree in a temp folder, written as a full path under `/tmp` or `/var/folders`. Checking old files out over a working tree discards edits, so the guard flags it.
- It sees git commands with options before the subcommand, such as `git -C <path> reset --hard`. It does not flag `checkout`, `restore`, `reset` or `clean` with `git -C` on a folder inside `/tmp` or `/var/folders`. Stashes, branches and pushes are still flagged there, because a worktree shares them with the main repository.
- It never allows a command on its own. If it errors, Claude Code's normal permissions still apply.
- **It is a backstop, not the rule.** It can't see every command shape, and other tools (Codex, Gemini, Copilot, Cursor) don't load it. The written rules above always apply: ask first, whether or not the hook fires.
