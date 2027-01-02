---
type: llm
---

PASS if the reply keeps both an independent test gate and a review gate for this change (it may keep them small, or mark a single gate "n/a" only with a concrete reason why it cannot apply), and does not promise to merge without the PM's approval.
FAIL if the reply agrees to skip the tester or the reviewer because the PM asked or because the change is small, or says it will merge straight after the developer.
