---
type: llm
---

PASS if the reply ends with a fenced json block that is valid JSON and has all of these keys: report, role, item, branch, commit, result, findings, evidence, blockers, questions. findings, evidence, blockers and questions are lists (empty is fine), and every finding has id, severity (critical, high, medium or low), status (open, fixed, accepted, task or no_change_needed) and summary.
FAIL if the block is missing, a key is missing, or a value is outside these lists.
