# Plan

What comes next for my-tech-team. What happened so far is in the [status log](status.md). A box is ticked only when the item is on `main`.

## v0.4.0: better guard and checked reports
Design: [v0.4.0](design/v0.4.0.md).

- [ ] Release v0.4.0

## v0.4.1: better checks
Slides: [video ideas](slides/video-ideas.html). Approved by the PM on 2026-12-31. Starts after v0.4.0 is released. All gates stay on for every item.

- [ ] **What else could this break?** The reviewer lists what depends on the change, and proves the riskiest part by running it.
  - Accept when: a bug is planted outside the changed code, and the reviewer finds it.
- [ ] **A saved recipe for running each app.** One short file per project: start, check it is ready, use it, save evidence, close it. No passwords or keys. QA writes it and keeps it correct.
  - Accept when: a fresh QA agent runs a practice app from the recipe alone.
- [ ] **Show what we understood.** The lead restates the goal before designing. Every new screen gets two or three quick throwaway versions, and the PM picks one. Changes to an existing screen skip this. None of the throwaway code ships.
  - Accept when: given a vague request, the lead restates it before designing, and a new screen gets its quick versions.
- [ ] **Break the code on purpose.** Only for tests that also pass on the old code: the tester breaks the code for a moment, and the test must fail.
  - Accept when: a test that can't fail is planted, and the tester catches it.
- [ ] **Keep the skills short.** The six skills together have no more words than in v0.4.0.

An idea that doesn't pass its own test is dropped from the release, and the PM is told.

## v0.5.0: overnight plan
Builds on standing approval, change 9 in the [Agent SDK design](design/agent-sdk.md). It needs its own design, slides and full security review before any building.

- [ ] **Evening:** the PM approves the items, their order, what runs in parallel and on which machine, the spending limit and the stops.
- [ ] **Night:** testing, review and QA stay on. Choices are logged. Work goes to a milestone branch, never `main`. Risky actions and anything public wait for the PM.
- [ ] **Morning:** the PM gets what was finished with evidence, what was decided and why, what needs an answer, and the cost.
- [ ] **Stops:** the plan is finished, the spending limit is reached, an item fails two rounds, or the PM stops it. It never extends itself.

## Fixes with a date
- Guard findings G16, G17, G20, G22 to G27, G29 to G32, G34 to G37, Q1, R1 and R2 (all low), the three missing tests in R3, and `find` with any option before an outside folder. Skill text: U1 (QA's `blocked` rule needs an exception for a scenarios job and a claim check, and a way to pass after the PM has done the steps) and U2 (what the tester and QA do when someone else's uncommitted file is in the tree) and W1 (QA's table doesn't show which rows were kept from an earlier commit) and Q4 (a tester that ran nothing still writes `pass`; the checker refuses it). U1 also covers the `checks` line in the QA skill. Owner: developer. Due 2027-01-31. Details: [status log](status.md).

## Later
Lines with their triggers are in [Agent SDK design](design/agent-sdk.md#later-lines) and [v0.4.0 design](design/v0.4.0.md#later-lines).
