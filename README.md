# my-tech-team

Team-role skills for AI coding agents. You are the project manager (PM). The skills give the agent six roles: lead, developer, tester, reviewer, QA and marketer.

See the overview slides: [docs/slides/my-tech-team.html](docs/slides/my-tech-team.html). Download the file and open it in a browser.

## Roles

| Skill | Role |
|---|---|
| `lead` | Plans the work, designs large items, controls the gates and reports to you. |
| `developer` | Builds one item. Writes the tests first. |
| `tester` | Tries to break the item. Adds tests. |
| `reviewer` | Reviews code, design, security and privacy. |
| `qa` | Checks the real product. Writes the steps that you use to check it. |
| `marketer` | Writes research, release text and content. Does not publish. |

Each skill is in its own folder: `skills/<role>/`.

## Install on Claude Code

1. Add the marketplace:

   ```
   /plugin marketplace add Thamzy265/my-tech-team
   ```

2. Install the plugin:

   ```
   /plugin install my-tech-team@my-tech-team
   ```

3. Start the lead:

   ```
   /my-tech-team:lead
   ```

The plugin adds about 500 tokens to each session. Each skill loads its full text only when it starts.

## Install on Codex, Gemini CLI, GitHub Copilot or Cursor

1. Clone this repository.
2. Copy the folders in `skills/` into the `.agents/skills/` folder of your project.
3. If a skill with the same name is already in that folder, rename the new folder. Change the `name:` line in its `SKILL.md` to the same new name. The skills refer to each other by these names (for example `developer`, `qa`). If you rename a skill, change those references too.

## Set up your project

Add a "Team setup" section to the `CLAUDE.md` or `AGENTS.md` file of your project. Write the check command, the run command, the project phase and the project rules. If you do not write a value, the skills use the default values. The default values are in the design document: [docs/superpowers/specs/2026-10-12-my-tech-team-design.md](docs/superpowers/specs/2026-10-12-my-tech-team-design.md).

## Models and agents (Claude Code)

On Claude Code, the plugin has one agent for each role. Each agent has a model, an effort level and the tools that its work needs:

| Role | Model | Effort | Tools |
|---|---|---|---|
| Lead | your session model | your setting | all |
| Developer, tester, QA | Sonnet | medium | all |
| Reviewer | Opus | high | read, shell and skills. It has no edit tools |
| Marketer | Sonnet | medium | files and web. It has no shell |
| Scout (lookups for the lead) | Haiku | low | read, and shell for search only |

The lead sends each role to its agent. When an item fails a review, test or QA round, the lead increases the effort of the role one time. When the item fails again, the lead stops and finds the cause. The lead then changes the brief or divides the item, and tells you. The role tries one more time on Opus. If that is not successful, the lead asks you what to do.

To change the model for a role in your project, add an "Agent models" line to Team setup. Example: `Agent models: developer: opus; reviewer: fable, xhigh`.

The agents use the model names `sonnet`, `opus` and `haiku`. Claude Code changes these names to the newest models that your version knows. If your organisation limits models with `availableModels`, that limit applies to the agents too.

Codex, Gemini CLI, GitHub Copilot and Cursor do not use the agents. They use the skills as before.

## How the lead controls the gates

- Each role ends its report with a small JSON block. The lead examines it with a script that needs Python 3. A report without a correct block does not pass the gate.
- Each gate applies to one commit. If the product code changes after that commit, the gate starts again for the change.
- For large items and items with a user interface, QA writes test scenarios before the developer starts. The developer does not read them.
- `docs/status.md` starts with the current state. Use a new session for each plan item. The lead continues from that file.
- One time in each session, the lead looks for a new version of the plugin. The lead tells you, but does not install it.

## Testing tools

The team tests with automation tools. It uses Playwright for web products. It uses Maestro for mobile products.

Evidence is in two places:

- Screenshots go in `docs/qa/<milestone>/screens/`. You commit them.
- Videos go in `qa-artifacts/`. You do not commit them. Add `qa-artifacts/` to your `.gitignore` file.

The team asks you once before it installs a tool. It records your answer under "Approved tools" in Team setup. After that, it does not ask again.

You check only the items that need you. The team does the other checks.

## Safety hook

This plugin contains a hook. The hook runs on your computer with your permissions. It examines each Bash command before the command runs. Other tools do not load the hook.

When a command is risky, the answer depends on who runs it:

| Who runs the command | What the hook does |
|---|---|
| You or the lead, in your session | It makes Claude Code ask you. |
| A role agent (developer, tester, reviewer, QA, marketer) or the scout | It refuses the command immediately. It gives the reason and, if possible, a safe alternative. |
| Other agents | It makes Claude Code ask you. |

When a role still needs the command, the lead asks you. If you say yes, the lead runs that command in your session. The other work continues.

If your application can answer permission requests, set the environment variable `MY_TECH_TEAM_GUARD` to `ask` before you start Claude Code. The hook then asks for role agents too.

A session that you start with `claude --agent my-tech-team:<role>` counts as a role agent. In it, the hook refuses the command and does not ask you. `MY_TECH_TEAM_GUARD=ask` changes that.

The hook never allows a command by itself. In a session that cannot ask you (for example `claude -p` or CI), a command that needs your answer does not run.

The hook looks for these commands:

- Deleting files outside the project.
- `git reset --hard`.
- Discarding uncommitted work with `git restore`, `git checkout` or `git stash`.
- `git clean`.
- A force-push.
- Deleting branches or tags.
- Killing other processes. A role can stop a process that it started.
- Erasing simulators or emulators.
- Dropping databases.
- `sudo` or `doas`.
- Piping a download into a shell.
- Global installs. This includes `pip`, `bun`, `cargo`, `go`, `gem`, `uv tool` and `pipx`.
- Changing system, shell or Claude Code settings.

The written rules in every skill apply on all tools.

## Test evidence

Each skill was tested with fresh agents before and after the skill was written. See [docs/testing/pressure-tests.md](docs/testing/pressure-tests.md) and [docs/testing/results/](docs/testing/results/). The v0.2.0 results are in [docs/testing/results/v0.2.0.md](docs/testing/results/v0.2.0.md), the v0.3.0 results are in [docs/testing/results/v0.3.0.md](docs/testing/results/v0.3.0.md), and the v0.4.0 results are in [docs/testing/results/v0.4.0.md](docs/testing/results/v0.4.0.md) and [docs/qa/v0.4.0.md](docs/qa/v0.4.0.md). Example evidence is in [docs/testing/examples/evidence/](docs/testing/examples/evidence/).

## Important

- The team does not push, publish or send messages. You do these tasks.
- The lead merges a change only after you approve the merge.
- The privacy checklists are not legal advice.
- The checklists for security and accessibility are dated. Check the current sources before you rely on a rule.

## License

MIT. See [LICENSE](LICENSE).
