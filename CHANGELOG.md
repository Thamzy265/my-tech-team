# Changelog

All notable changes to this project are recorded here. The format follows Keep a Changelog, and versions follow Semantic Versioning.

## [Unreleased]

## [0.4.0] - 2027-01-01

Version 0.3.1 was never released. Its changes are part of this release. To go back, install 0.3.0.

### Added

- **A report the lead can check.** Every role report ends with a JSON block. `skills/lead/scripts/check_report.py` checks it. It needs Python 3; without it, the lead checks by hand.
- A tester or QA `pass` on a commit must say which checks ran. The check refuses it if nothing passed, and refuses any `pass` with a failed check. It can't tell whether the numbers are true.
- **Gates are tied to a commit.** When product code changes after a gate passed, that gate runs again, on the change. Changes to docs, test files, `.maestro/` and `playwright.config.*` don't count.
- The check prints a `confirm:` line for each Medium or higher finding that isn't fixed, so the lead checks the PM's decision, the plan line or the reason.
- QA writes use scenarios before the build. The developer doesn't see them.
- After two failed rounds the team stops and looks at the design again, before one last try.
- The lead works in short sessions. The status log starts with a `Current state` section that a new session reads first.
- `skills/lead/scripts/version_check.sh` says when a newer release exists. It contacts GitHub once per session and sends no data.
- `scripts/lint_release.py` checks that the version matches everywhere.
- Evals for `claude plugin eval` (needs Claude Code 2.1.269 or later). They have not been run. Running them costs money.

### Changed

- **The guard refuses role agents at once.** It gives the reason and, if there is one, a safe alternative, and the role carries on. Before, a role waited for the PM. Your own session is still asked. Set `MY_TECH_TEAM_GUARD=ask` to be asked for role agents too. A session started with `--agent my-tech-team:<role>` counts as a role.
- **The guard ignores most text that nothing runs**, such as a commit message or a search.
- The guard lets a command stop a process that it started, install into a virtual environment, and run `playwright install --dry-run` or `--list`.
- Deletes and recursive permission changes by absolute path pass inside the project, if the session's folder has its own `.git`. They are still refused from a subfolder and inside `bash -c "..."`.
- Findings go in one list, with one fix round and one re-check. A new Low or cleanup finding in a re-check becomes a dated task.
- The lead splits big items into parts of about one day of building.
- For large items the tester reads the design and reports spec gaps before the deck goes to the PM.
- A role that waits for the PM's yes carries on with other work.
- The lead logs start, finish and waiting time. The PM update has a "Waiting time" section.

### Fixed

- The guard no longer asks when `-g` is a test filter, such as `playwright test -g "name"` run through a package manager. Global installs are still caught, also behind a runner and with a version.
- The guard sees git commands with options before the subcommand, such as `git -C <path> reset --hard`. File commands in a throwaway worktree under a temp folder pass.
- The guard judges each `git restore` on its own.
- The reviewer's verdict rules no longer give two answers for an open Low finding.
- The tester and developer skills use a throwaway worktree for old code. The reviewer reports a missing Later line to the lead; it can't edit the plan.

### Tested

- Automated tests for the guard and the report check, and scenarios with fresh agents. See `docs/testing/results/v0.4.0.md` and `v0.3.1.md`.
- Claude Code sessions with a scripted model, and six short runs of the tester with a real model. See `docs/qa/v0.4.0.md`.
- A replay of 962 logged commands gave no new false prompts from real work (an earlier build of the guard).

### Known gaps

The guard catches accidents. It is not a security barrier.

- **Caught by 0.3.0, missed now:** a script written as plain text, then copied or moved and run in the same call; a `package.json`, CI, Compose or Ansible file written and run in the same call; `npm exec npm@<version> update -g` or `uninstall -g`; a document inside backticks that runs; some `kill -9` forms with a process number that isn't the command's own; a quoted `shutdown` that runs indirectly, or through PowerShell; an absolute delete of a folder that holds other repositories or worktrees, such as `<project>/.claude/worktrees/*`.
- **Missed, as in 0.3.0:** `npx playwright@<version> install`; `find` with an option before a folder outside the project, such as `find -L`; `git -C` with escaped quotes inside `bash -c`; `npx npm@<version> update -g`.
- **Refused although harmless:** a comment, or a merge, tag or stash message, that names a guarded command; `git -C <path> clean -nfd`, which only lists files; an absolute project delete in the same command as, for example, `docker compose`; some `pip` forms inside a virtual environment, more of them on Debian 12; some `playwright install --dry-run` forms; `pnpm e2e -g "name"` (use `pnpm run e2e -g "name"`).
- The guard does not follow symlinks. Input of about 400,000 characters can take longer than the hook's time limit, and the command then runs.
- A tester that ran nothing can still write `pass`. The report check refuses it, and the lead asks again.
- Only the tester's report was checked with a real model in a Claude Code session, not the reports of the developer, reviewer and QA.
- Not tested: Windows, and installs on Codex, Gemini CLI, GitHub Copilot and Cursor.

## [0.3.0] - 2026-10-22

### Added

- One Claude Code agent per role in `agents/`, each with its own model, effort and tools, and its role skill preloaded: developer, tester and QA on Sonnet (medium); reviewer on Opus (high) with no edit tools; marketer on Sonnet (medium) with no shell.
- A Haiku scout agent for the lead's lookups ("where is X", "what calls Y"). It is not a role.
- The lead dispatches each role to its agent, escalates on failure (more effort, then Opus, then a blocker to the PM) and starts the developer on Opus for data-model, public-API, personal-data or multi-module items.
- An "Agent models" line in Team setup changes a role's model or effort for a project.
- `scripts/lint_agents.py` checks the agent files in CI.
- Research, design, plan and slides for this release in `docs/`.

### Tested

- A spike showed Claude Code honours each agent's model, effort and preloaded skill, and runs the guard hook for agents' commands.
- One core scenario per role passed at the new settings; a new lead scenario failed with v0.2.1 and passed with v0.3.0; real-agent checks passed.

### Known gaps

- The reviewer and the scout keep a shell for search, so they are not strictly read-only; the guard and the PM's permission mode apply.
- The marketer can't list or search folders; the lead's brief names each file.
- The other role scenarios were not rerun at the new settings, and cost per finished task was not measured.

## [0.2.1] - 2026-10-13

### Fixed

- The guard now asks before more risky commands: discarding uncommitted work with `git restore`, `git checkout -- .` or `git stash drop`; `find -delete` outside the project; system-wide installs with pip, bun, cargo, go, gem, uv tool or pipx; `doas` and path-qualified `sudo`; and `kill -s KILL`.
- The lead briefs the marketer only after the PM's release approval is recorded in `docs/status.md`. The marketer checks for that line before it starts.

### Tested

- The lead's full release chain was run end to end in a real Claude Code session.

### Known gaps

- Installs on Codex, Gemini CLI, GitHub Copilot and Cursor are format-validated but not run.
- Maestro was not run for real. The guard is a backstop, not a guarantee.

## [0.2.0] - 2026-10-13

### Added

- Automation-first QA with screenshot and video evidence.
- End-to-end tests written by the tester.
- Test hooks added by the developer.
- Host safety rules in every skill. The team asks once before it installs a tool.
- The Claude Code guard hook for risky Bash commands.
- The lead's "What we checked / What only you can check" update.
- The `qa-artifacts/` convention for videos that are not committed.

### Changed

- The PM update format.
- The plan slide of the deck template.
- The guard reads only the command, not its description.

### Known gaps

- Maestro was not run for real.
- The guard is a backstop, not a guarantee. It needs `sh`. On Windows it needs a POSIX shell such as Git Bash.

## [0.1.0] - 2026-10-13

### Added

- Six skills: lead, developer, tester, reviewer, qa, marketer.
- System design, UI/UX, security and UK + EU privacy checklists as references.
- MVP-first phases and the Later list with triggers.
- Slide deck template for large items, and the overview deck for this system.
- Claude Code marketplace, linter and CI checks.

### Known gaps

- The lead's full release chain (feature review → release notes → release approval → marketer) was tested in parts, not end to end.
- Installs on Codex, Gemini CLI, GitHub Copilot and Cursor are format-validated but not run.

## Review schedule

Review every reference file before 2027-10-12. Check WCAG, OWASP, Core Web Vitals thresholds and ICO guidance for changes.
