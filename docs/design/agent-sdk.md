# Running my-tech-team through the Agent SDK — design note

Date: 2026-12-30 — Size: large — new integration, new trust boundary (an app that records approvals) — Phase: MVP — Status: draft, waiting for PM

## Context
The PM wants an app that runs several teams at once and shows one list of what needs an answer. The app lives in its own repo. This note covers how it runs this plugin, and what the plugin must change. Today the plugin assumes a person at a terminal. The [usage review](../research/usage-review-2026-12.md) shows roles waited about 487 h and worked about 105 h.

## Requirements and non-goals
- Functional: run the existing roles; send risky requests and questions to one list; continue after an answer; show who is working; stop at a spending limit.
- Non-functional: the plugin still works in the CLI and desktop app with no app present.
- Non-goals: the app's screens, 3D, voice, more than one user, a second copy of the role instructions.

## Top 3 qualities
| Quality | Target | How we check it |
|---|---|---|
| Safety | No risky command runs without a recorded approval | The stop list replayed against a throwaway repo |
| Little waiting | None of the routine commands in the usage review raises a request | Replay of the 93 commands |
| Recoverable | An item continues after a restart, with no gate lost or repeated | Kill the process at each stage |

## Estimate
Trivially small: one user, a few teams, a few thousand events a day. SQLite is enough.

## Options
### A: Agent SDK runs the plugin as it is, and app code holds the approvals
The SDK loads the plugin from a local path. The lead is one session per item, and roles stay plugin agents. Hooks report activity. `canUseTool` sends requests to the app. Code, not a prompt, decides whether a merge is allowed.
- For: one set of role instructions; the CLI keeps working; live control.
- Against: relies on a few behaviours the docs don't confirm (see "Checks first").

### B: Rebuild the team as code
The app starts each role itself, in a fixed order, with no lead session deciding.
- For: the strictest order, and the cheapest lead.
- Against: two versions of the team to maintain; loses the lead's judgement; most work.

### C: Headless `claude -p`
One command per task. `defer` pauses a risky command and resumes later.
- For: simplest; a documented long pause.
- Against: one pending call at a time; weak live view and control.

## Decision
Recommended: **A**, with one idea from B: gates and approvals are checked by code. C is the fallback for long waits. Waiting for PM. See [ADR 0001](../adr/0001-run-the-plugin-through-the-agent-sdk.md).

```text
App (own repo): decision list, approval rules, events, spending limit
  | canUseTool: allow or deny       ^ hooks: who is doing what
Lead session, one per item (Agent SDK + this plugin)
  | dispatches
developer, tester, reviewer, QA, marketer, scout  ->  role report (fixed format)
```

## What the SDK gives us
Read in the docs on 30 Dec 2026, partly through summaries of long pages. Not tested.

| Need | SDK feature | State |
|---|---|---|
| Load the plugin | `plugins: [{type: "local", path}]`; a missing path is skipped silently, so check the init message | Documented |
| Know which role asks | `canUseTool` options carry `agentID` | Documented |
| Wait hours for an answer | Permission prompts don't time out | Documented; not tested over hours |
| Guard's "ask" reaches the app from a role | Implied by `agentID` | **Check first** |
| The same from a background role | — | **Not documented** |
| See who is working | `SubagentStart`, `SubagentStop`, `agent_id` in hook input | Documented |
| Spending limit | `maxBudgetUsd`: an estimate that can overshoot; includes roles | Documented |
| Continue after a restart | `resume` with the session ID, same computer | Documented; what happens to a running role is not |
| Roles asking the PM directly | `AskUserQuestion` is not available to roles | Go through the lead |
| Fixed-format role reports | `outputFormat` covers the whole session, not a role | We define our own |

## What the plugin needs
| # | Change | Why | Helps without the app? |
|---|---|---|---|
| 1 | Guard ignores words in quotes, heredocs and searches; roles may stop their own test processes | Routine work must not fill the list | Yes |
| 2 | Guard has two modes. `refuse` (CLI, background roles): instant no, with a safe alternative. `ask` (app): the request goes to the list. The PM's own session is always asked | A refusal would hide the request from the app; a question stalls the CLI | Yes |
| 3 | Each role ends with a small fixed-format report: item, commit, gate, verdict, findings, evidence, blockers, questions | The app and the lead can check a gate without reading prose | Yes |
| 4 | Roles return questions with options and a recommendation; the lead asks the PM | Roles can't ask directly | Yes |
| 5 | One lead session per item; current state on one page; the lead can restart from files alone | Long lead sessions are costly, and restarts happen | Yes |
| 6 | Stop after two failed rounds, then re-read the design or split the item | One item reached round 18 | Yes |
| 7 | QA writes acceptance scenarios before the build; platforms nobody can run are named in the design | Bugs passed every gate | Yes |
| 8 | Automatic skill tests and a version check | Installs drift; behaviour must not change unnoticed | Yes |
| 9 | Standing approval with a scope, stops and an end; under it the lead decides, logs and continues | Needed for autopilot | Partly |

All four gates stay on for every item, including under a standing approval. This replaces "gates by risk" in the usage review.

## Failure plan
| Failure | What happens |
|---|---|
| App is down | A request gets a deny with "queued, carry on with other work". Nothing risky runs |
| No answer for hours | The request stays open. If the check below fails: deny, queue it, and retry after approval |
| The same request arrives twice | One request ID per tool call, so one entry and one answer |
| Role report missing or invalid | The gate counts as not passed. Ask once more, then raise a blocker |
| Process restarts | Read the item's state from Git and the log. Rerun the unfinished role, never skip it |
| Spending limit reached | Stop after the current step and tell the PM. Never raise it automatically |

## Observability
Two numbers: hours waiting against hours working, and cost per item. Error logs hold no command text.

## Trust boundaries and abuse cases
- Boundaries: files, web pages and tickets that a role reads; the app's approval endpoint; role reports.
- "As a malicious web page I tell a role that the PM approved it." Mitigation: only the app's code records approvals. Agent text never counts.
- "As a confused role I write a standing approval into the log." Mitigation: the app's record decides; the log line is only a copy.
- "As a role I edit the guard, settings or limits." Mitigation: a sixth stop. These always need the PM.
- "As a role I report a pass for a commit nobody tested." Mitigation: the report names the commit, and code compares it with the branch before a merge.
- The guard matches text and can be evaded. Use a sandbox and a user without admin rights as well.

## Privacy
Not legal advice. Items marked "PM decides" need a decision before the build.

| Field | Purpose | Lawful basis (PM decides) | Retention | Shared with | Notes |
|---|---|---|---|---|---|
| PM's exact approval words | Prove what was approved | PM decides — options: legitimate interests, or outside scope if purely personal use | PM decides — suggest the life of the project | none | |
| Event summaries | Live view | as above | PM decides — suggest 30 days, deleted by a job | none | Secrets removed before storing |
| Session transcripts | Resume work | as above | 30 days (Claude Code default) | Anthropic processes prompts | May contain personal data from project files |

- Fields removed: raw command output, voice recordings.
- DPIA screening: "new technology or AI" — PM decision needed if anyone else's personal data is in a project.
- Children likely: no. Automated decisions about people: none. Special category data: none expected.
- New vendors: none beyond Anthropic. Work projects need the employer's agreement first.
- Private defaults: one user, private network. Export and delete: per project, including transcripts.
- Marketing consent: n/a. Record of processing: PM decides if work projects are added.
- Escalated to PM: lawful basis, retention, any work project.

## Checks first
Throwaway code in a throwaway repo, with a spending cap. No app.

| # | Check | Pass |
|---|---|---|
| 1 | Plugin loads | Six agents, with the right models and skills |
| 2 | Guard's "ask" from the lead, a role and a background role | Each reaches `canUseTool` with the right agent ID |
| 3 | Answer after an hour | The role continues where it stopped |
| 4 | Restart during a role's work | The lead continues, and no gate is lost |
| 5 | A stop-list command under a standing approval | Still held |
| 6 | One small item, start to finish | Cost and time recorded |

If 2 or 3 fails, use deny, queue and retry. If 1 fails, option A is off.

## Rollout and rollback
1. v0.3.1: merge the open pull request "fewer false guard prompts and fewer review rounds".
2. Run the checks above.
3. v0.4.0: changes 1 to 8. Useful in the CLI even if the app is never built.
4. App, first version: the decision list for one project.
5. v0.5.0: change 9, with a full security review.

Rollback: reinstall the previous tag. The guard's mode is one setting. Role reports add to the current text and don't replace it.

## Later lines
- Running a team on a second computer — one is enough to prove the idea — trigger: 1 project that the first computer can't build — noted 2026-12-30 by lead
- Fixed workflow in code (option B) — the lead's judgement is still useful — trigger: the lead skips or misorders a gate in > 1 of 20 items — noted 2026-12-30 by lead
- Designer role — waiting and reliability come first — trigger: v0.5.0 released, or 1 new product needs branding — noted 2026-12-30 by lead

## Sources
Agent SDK docs: [TypeScript](https://code.claude.com/docs/en/agent-sdk/typescript), [approvals](https://code.claude.com/docs/en/agent-sdk/user-input), [hooks](https://code.claude.com/docs/en/agent-sdk/hooks), [plugins](https://code.claude.com/docs/en/agent-sdk/plugins), [subagents](https://code.claude.com/docs/en/agent-sdk/subagents), [sessions](https://code.claude.com/docs/en/agent-sdk/sessions), [structured outputs](https://code.claude.com/docs/en/agent-sdk/structured-outputs), [agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop), [secure deployment](https://code.claude.com/docs/en/agent-sdk/secure-deployment).
