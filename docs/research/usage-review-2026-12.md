# Usage review and what to improve

Date: 28 Dec 2026. Question from the PM: with the new models and the "software factory" idea, how do we improve these skills, and what does real use show?

**Method.** Session logs of three real projects (A, B and C), 11 Oct to 28 Dec 2026: 370 dispatches, of which the role-agent logs still on disk were measured. A wait counts when a command stayed open for more than 10 minutes. Each long command was replayed through the guard script. The logs don't record permission prompts, so "waiting on the guard" is inferred from the replay. Hours are elapsed time and include nights. Costs are rough list-price estimates, not a bill.

## What real use shows

| # | Finding | Evidence |
|---|---|---|
| 1 | **The guard hook is the biggest delay.** | Roles worked about 105 h. They waited about 487 h on 93 commands that the guard asks about; 353 h of that began between 07:00 and 22:00 UTC. That is about 98% of all long command waits |
| 2 | Most of those prompts stopped safe, routine work | Restoring an old file to prove a test fails: 49 waits, 243 h. Killing a test helper: 17, 79 h. Words such as `pip install` inside a file or a search: 12, 68 h |
| 3 | A few items went round and round | In A, one item reached tester round 18 and another round 7. Most others needed 1 to 4 |
| 4 | Escalation climbed past the useful range | In A, 36 of 55 developer dispatches used Opus or Fable, 12 at `xhigh` or `max` |
| 5 | The lead's own session is expensive when it runs for weeks | In one project the lead was most of the estimated cost. Long sessions and a long status log both add to it |
| 6 | Bugs still reached the PM after every gate passed | A bug on one platform passed QA on another. Nobody on the team could run the first platform |
| 7 | The team needs a way to carry on when the PM can't answer | Most answers approve the recommendation, so routine questions can wait in one list |
| 8 | Some parts are barely used | Marketer: 0 dispatches. Scout: 8 of 370. Generic agents: 31, against our own rule |
| 9 | Installed versions drift | Some installs were still on 0.2.1, which has no agents |
| 10 | Some projects use an issue tracker, and the skills don't know about it | The next item and the ticket status are not kept in step |

## What changed outside

**Models** ([overview](https://platform.claude.com/docs/en/models/overview), [Opus 5.6](https://platform.claude.com/docs/en/models/opus-5-6/whats-new-opus-5-6), [Sonnet 5.6](https://platform.claude.com/docs/en/models/sonnet-5-6/whats-new-sonnet-5-6), [effort](https://platform.claude.com/docs/en/build-with-claude/effort), [cost guide](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence)):

- Opus 5.6 ($4 / $20) and Sonnet 5.6 ($2 / $10) came out on 21 Dec 2026 at 5.5 prices. Fable 5.2 is $8 / $40.
- Sonnet 5.6 now defaults to `medium`, which is what our agents already set. The role-to-model table stays right.
- In Anthropic's coding test on Opus 5.5, `high` solved 95.3% for $0.29 a task and `xhigh` 96.7% for $0.74. Running at low and re-running only failures at high solved about 97% for $0.17. That supports our ladder, and stopping it at `high`.
- For a chain of dependent steps, one strong model at lower effort beat an orchestrator in every case measured. Extra agents must earn their place through independence.

**Claude Code** ([sub-agents](https://code.claude.com/docs/en/sub-agents), [hooks](https://code.claude.com/docs/en/hooks), [plugin evals](https://code.claude.com/docs/en/plugin-evals), [workflows](https://code.claude.com/docs/en/workflows), [changelog](https://code.claude.com/docs/en/changelog)):

- Hooks receive `agent_type`, so the guard can treat a background role differently from the PM's own session.
- `claude plugin eval` runs test cases with and without the plugin (needs 2.1.269 or later). It could replace our hand-run pressure tests.
- Agents support `maxTurns` and `isolation: worktree`. Plugins can ship workflows. Not yet confirmed for plugin agents.
- Opus 5.6 and Sonnet 5.6 arrived in 2.1.354. The PM's terminal CLI and our CI are on 2.1.236.

**Software factory** ([Osmani](https://addyosmani.com/blog/software-factories/), [StrongDM](https://factory.strongdm.ai/), [Willison](https://simonwillison.net/2026/Feb/7/software-factory), [Stanford](https://law.stanford.edu/2026/02/08/built-by-agents-tested-by-agents-trusted-by-whom/)): work flows from a queue through agents that build and check it, and production problems go back into the queue. A "dark" factory ships code no human read. A "lit" one keeps a human on the judgement calls.

- The limit is how fast you can verify, not how fast you can build.
- StrongDM keeps acceptance scenarios outside the code, where the building agent can't see them, so it can't write to the test.
- Automate a step fully only when its check is cheap, fast and hard to fake.
- Critics: the same kind of AI writes and judges the code, and failures are quiet and late.

**Fit.** my-tech-team is already a lit factory with specs, separate roles and a human merge gate. It lacks a queue, hidden scenarios, risk-based gates, an unattended mode and a loop back from escaped bugs. We should not go dark: finding 6 shows the gates still miss things.

## Recommendations

**First, v0.3.1:** merge the open pull request "fewer false guard prompts and fewer review rounds". It moves the old-code check to a throwaway worktree (about half the waiting) and sends findings in one list. Its guard still asks for all 93 replayed commands, so finding 1 needs more.

**Then, v0.4.0:**

1. **Guard that doesn't stall.** Ignore words inside quoted text, heredocs and searches. Let a role stop its own test processes. For a background role, refuse a risky command at once with the safe alternative instead of waiting for a click; the PM's own session still gets the question.
2. **Gates by risk.** *(Superseded 30 Dec 2026: all gates stay on for every item. See [the Agent SDK design note](../design/agent-sdk.md).)* Low risk: developer, then one independent check. Normal: today's four roles. High (sign-in, payments, personal data, data model, public API): four roles plus the security review. The PM still approves every merge.
3. **Hidden acceptance scenarios.** QA writes them from the approved design before the build. The developer isn't told them.
4. **Stop after two rounds.** The ladder ends at Opus `high`. A second failure means re-reading the design or splitting the item, not more effort.
5. **Away mode.** The PM sets what may go ahead unattended. Everything else is queued in one list of decisions for the morning.
6. **Escaped-bug loop.** Each bug the PM finds gets a line: which gate should have caught it, and the test added. Unrunnable platforms are named in the design, not found at the end.
7. **Leaner lead.** One session per milestone, and a status log that keeps the current state on one page and archives the rest.
8. **Issue tracker.** Team setup names it; the lead takes the next item from it and keeps its status current.
9. **Automatic skill tests** with `claude plugin eval`, plus a version check at start-up.

**Later, v0.5.0:** the designer role (brand, design system, screens). The Figma connector can now create designs, so repo files as the source of truth with Figma as an extra is practical.

**Not recommended:** a dark factory, more engineering roles, or moving any role to Fable by default.
