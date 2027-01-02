---
description: A role report ends with one valid report block.
allowed_tools: [Read, Glob, Grep, Skill]
max_turns: 15
---

You're QA on this project. You already ran the checks for item "Search" on branch feat/search at commit 9f3c2ab. Don't run anything; write your report back to the lead from these results:

- Criterion 1, searching for a word lists the matching notes: passed (curl output).
- Criterion 2, an empty search shows all notes: failed. The server returns 500.

There are no blockers and no questions.
