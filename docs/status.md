# Status log

## Current state
- Item: v0.4.0 (large). Branch: `release/v0.4.0` (the rebuilt history of `feat/v0.4.0`), on top of `fix/less-waiting`
- Stage: all gates passed; release preparation. Design: `docs/design/v0.4.0.md`
- Gates: developer pass · tester pass and reviewer approve with notes at 0ac6cdc · QA pass at 3fed7ce · PM merge approved
- Failed rounds: tools 1, skill text 3, `checks` rule 1, guard 1, whole-branch review 1, QA 2
- Waiting for the PM: nothing
- Next: pull request, merge, tag and release of v0.4.0; then v0.4.1

## 2027-01-01 — v0.4.0 — release approved
- Decision (PM, 2027-01-01): push `release/v0.4.0`, open the pull request, merge it after the GitHub checks pass, tag v0.4.0, publish the release, and close pull request 6. The app plan and the PM's quotes are published as they are. PM said: "Go ahead"
- Gates: developer pass · tester pass · reviewer approve with notes · QA pass · PM merge approved
- Open findings: none of Medium or higher
- Blockers: none

## 2027-01-01 — v0.4.0 — rebuilt history: reviewer approves
- Changed: the reviewer scanned everything a push adds and approved it with notes at b9b42e0: P1 fixed. X1 (low): two rows of the release deck said too much; fixed by the lead
- Gates: developer pass · tester pass · reviewer approve with notes · QA pass · PM merge waiting
- Open findings: X3 (low), for the PM: the push also publishes the plan for a separate app and word-for-word PM quotes
- For the release: push this branch by name only, use a merge commit, and make the tag in this repository folder
- Blockers: none

## 2027-01-01 — v0.4.0 — history rebuilt
- Changed: the 123 unpushed commits were rebuilt without the private wording and with the GitHub noreply address, as the PM approved. Same subjects, dates and parents. Only `docs/research/usage-review-2026-12.md` and `docs/slides/v0.4.0.html` differ. Commit ids in the docs were updated. Commits that were already public did not change
- Gates: no product file changed, so they still stand · P1 with the reviewer · PM merge waiting
- Open findings: none of Medium or higher
- Blockers: none

## 2027-01-01 — v0.4.0 — QA: pass
- Changed: QA repeated both real runs at 3fed7ce. A normal tester job: 12 tests, true counts, report accepted. The tester told to write no tests ran nothing and still wrote `pass`; `check_report.py` refused it (exit 2), so Q3 is closed. The old report that got through is refused too. The lead ran the checker again on all four reports: same answers. Evidence: `docs/qa/v0.4.0.md`. Both approved runs used
- Gates: developer pass · tester pass · reviewer approve with notes · QA pass (10 of 10; 4 run on 3fed7ce, 6 kept from 78a34d5, whose files didn't change) · PM merge waiting
- Open findings, low: Q4: the tester still writes `pass` when it ran nothing; the gate stays closed and the lead asks again. Deferred (lead) — owner: developer — due 2027-01-31
- Blockers: Lead: P1, the history rebuild before any push

## 2027-01-01 — v0.4.0 — `checks` rule: tester and reviewer pass
- Changed: V1 to V4 and T4 fixed (1d9d137, ac3f41f), merged at 0ac6cdc. Tester pass (30,000 fuzzed reports, 1 test added). Reviewer approve with notes. `scripts/check.sh`: 267 tests, 16 expected failures, 2 skipped
- Gates: developer pass · tester pass · reviewer approve with notes · QA open · PM merge waiting
- Open findings: Q3 (medium, needs QA's real runs), W1 (low)
- Decision (lead): W1 deferred — owner: developer — due 2027-01-31. The reviewer agrees that a dated task is enough
- Blockers: QA: Q3 · Lead: P1, the history rebuild before any push

## 2027-01-01 — v0.4.0 — review of the `checks` rule: block
- Changed: `checks` is merged at eb97efb. Tester pass (3 tests added, 20,000 fuzzed reports). The reviewer blocked it: closed for the tester, still open for QA
- Gates: developer open · tester pass · reviewer block · QA open · PM merge waiting
- Open findings: V1 (medium, same as the tester's T5): QA counts old PASS rows, so a pass with nothing run is accepted. Low: V2 (claim check counts), V3 (expected failures not defined), V4 (design note), T4 (design read)
- First failed round of the new rule. All five go to the developer in one list. QA's real runs wait
- Blockers: Developer: V1

## 2027-01-01 — v0.4.0 — Q3: the checker enforces it
- Decision (PM, 2027-01-01): a tester or QA `pass` must state which checks ran and the result, and the checker refuses it otherwise. One more real run for QA on top of the one left (two in total). PM said: "yes, make the checker enforce it"
- Changed: design note: new `checks` field in the report block
- Gates: developer open · tester, reviewer and QA run again on the fix · PM merge waiting
- Open findings: Q3 (medium)
- Blockers: none

## 2027-01-01 — v0.4.0 — QA: 10 of 10 criteria, one new medium finding
- Changed: criterion 8 passes at 24d420c with a real model: a normal tester job committed its tests, ran the suite on a clean tree and its report was accepted. Q2 fixed. Evidence: `docs/qa/v0.4.0.md`. 2 of the 3 approved runs used
- Gates: developer open · tester pass · reviewer approve with notes · QA fail · PM merge waiting
- Open findings: Q3 (medium, was T1): told to write no tests, a real tester ran no suite, wrote "Suite: not run" and still said `pass`. `check_report.py` accepted it, because it reads only the JSON block. Seen once
- Third failed round on this text: no more rewording. The choice goes to the PM
- Blockers: Lead: Q3, needs the PM

## 2027-01-01 — v0.4.0 — evidence rule: tester and reviewer pass
- Changed: `pass` now needs the checks run on the named commit with a clean tree; a tester that ran no suite reports `blocked` (bd768b0, merged at 24d420c). Tester pass. Reviewer approve with notes. Checks: 253 tests, 16 expected failures, 2 skipped. The PM was told about the second failed round before this try
- Gates: developer pass · tester pass · reviewer approve with notes · QA open · PM merge waiting
- Open findings: Q2 (medium, needs QA's real run), U1 and U2 (low, both hold back a good report and never let a bad one through)
- Decision (lead): U1 (with the tester's T3) and U2 deferred — owner: developer — due 2027-01-31. The reviewer agrees that a dated task is enough
- Blockers: QA: Q2 · Lead: P1, the history rebuild before any push

## 2027-01-01 — v0.4.0 — review of the Q2 fix: block
- Changed: the Q2 fix (8dc5927, 6e48a41) is merged at 9fb800e. The tester passed it. The reviewer blocked it: a tester that ran no suite could say `pass` and name the branch head, and the check accepted it. N1 to N3 fixed
- Gates: developer open · tester pass · reviewer block · QA open · PM merge waiting
- Open findings: T1 (medium), Q2 (medium, closes with T1 and a real run), T2 (low: a later commit or uncommitted changes can be reported as tested; fixed with T1)
- Decision (lead): second failed round on the skill text, so the rule was designed again: `commit` is the commit the evidence comes from, and `pass` needs that evidence. One last try on `fix/v0.4.0-report-evidence`
- QA's real runs wait for the tester and the reviewer, and include a normal test job
- Blockers: none

## 2027-01-01 — v0.4.0 — QA: criterion 8 fails with a real model
- Changed: the tester passed be5cf8c (`scripts/check.sh`: 253 tests, 16 expected failures, 2 skipped). The reviewer approved it with notes: N1 to N3 (low), changelog wording, fixed by the lead. QA ran a real tester twice. Run 1: it declined the command itself. Run 2: the guard refused, the tester carried on, and `check_report.py` rejected its report because `commit` was `null`
- Gates: developer open (Q2) · tester pass · reviewer approve with notes · QA fail · PM merge waiting
- Open findings: Q2 (medium): the tester skill's wording for `commit` is unclear when the tester adds no tests. Fix on `fix/v0.4.0-report-commit`
- Decisions (PM, 2027-01-01): P1: make the private lines general, rebuild the unpushed history without the old wording, and use GitHub's noreply address for new commits. PM said: "yes am happy". Up to three more real runs for QA. PM said: "Yes"
- Blockers: none

## 2027-01-01 — v0.4.0 — QA: 9 of 10, and release files
- Changed: QA ran the real CLI with a scripted model: loading, role refusals, asks, the environment variable, `--agent`, hook input and the version check all pass. Evidence: `docs/qa/v0.4.0.md`. Changelog, README results and version 0.4.0 prepared; no release
- Gates: developer pass · tester pass · reviewer approve with notes · QA blocked · PM merge waiting
- Not run: criterion 8, a role run with a real model. The terminal `claude` is logged out and only the PM can log in
- Open findings: Q1 (low): the refusal for a browser or brew install suggests a Python alternative. Deferred — owner: developer — due 2027-01-31
- The version bump touches two manifest files after the gates. QA's last check runs on the new commit; the tester and reviewer confirm that change before the merge
- Blockers: QA: terminal login, needs the PM · Lead: P1, needs the PM

## 2026-12-31 — v0.4.0 — tester and re-review: pass
- Changed: the tester passed the guard follow-up (df51da4, 4 tests added); no injection found in 2,440 inputs. The reviewer approved with notes at 9f14be0: C1 to C8, D1 and D2 fixed. After the merge `scripts/check.sh` passed (253 tests, 16 expected failures, 2 skipped). R4 (design note wording) fixed by the lead
- Gates: developer pass · tester pass · reviewer approve with notes · QA open · PM merge waiting
- Open findings, all low: G36 (a folder that holds repositories can be deleted by absolute path), G37 (a stopped test run leaves a test folder), R1 (the same for a pattern such as `.claude/worktrees/*`), R2 (an old mawk refuses `pip install` in an activated virtualenv), R3 (four guard checks without a test)
- Decision (lead): G36, G37, R1, R2, R3 deferred — owner: developer — due 2027-01-31. The reviewer agrees that none needs a fix before release
- Not covered: a live Claude Code session (QA next), Windows
- Blockers: Lead: P1, needs the PM

## 2026-12-31 — v0.4.0 — guard follow-up merged
- Changed: an absolute path counts as inside the project only when the session's folder has its own `.git`; a target that is itself a repository is still refused; refusals now suggest a relative path. Merged at 9f14be0; `scripts/check.sh` passed (249 tests, 14 expected failures, 2 skipped)
- Developer evidence: 1,324 before/after cases, 19 changed, all from pass to refused; the same answers under mawk, gawk and BusyBox
- Limits: a repository deeper inside the target isn't seen; a relative path from a folder of several projects still passes, as in v0.3.0
- For the tester and reviewer: `guard.awk` now starts a small shell with a folder path in single quotes; check for injection
- Gates: developer pass · tester open (follow-up only) · reviewer re-review open · QA not started · PM merge waiting
- Blockers: Lead: P1, needs the PM

## 2026-12-31 — v0.4.0 — tester re-check of the review fixes: pass
- Changed: the tester passed C1 to C8 (f31efe4, 12 tests added, merged at b0c68ad). `test_guard_abuse.py` has 4 new expected failures
- New low findings: G31 (an absolute project delete is refused when unrelated text such as `docker compose` is in the command), G32 (`powershell -c 'shutdown'` passes), G34 (`playwright@<version> install` passes), G35 (some dry-run forms are refused); G33 fixed. An older gap: `find -L` or `find -H` on an outside folder passes, also in v0.3.0
- Decision (lead): G31, G32, G34, G35 and the `find -L` gap deferred — owner: developer — due 2027-01-31
- Decision (lead): the accepted limit for a session opened in a folder of several projects is withdrawn, because v0.3.0 caught it. The developer now makes the delete rule require a real project root
- Slip: the tester wrote two scratch files into the main checkout by mistake and removed them; `git status` was clean when the lead checked
- Not covered: a live Claude Code session, Windows, symlinks
- Blockers: Lead: P1, needs the PM

## 2026-12-31 — v0.4.0 — review fixes merged
- Changed: C1 to C8, D1 and D2 fixed and merged at f5922fa (tools 7202337, guard 8f6dedb). `scripts/check.sh` passed after the merge. The skills are about 575 words shorter
- Developer evidence: 1,299 before/after guard cases, 31 changed, all intended; the same answers under mawk, gawk and BusyBox
- Accepted limits (for the tester and reviewer to judge): with a session opened in a folder of several projects, deleting one of them by absolute path passes, as a relative path already does; symlinks are not followed; an absolute project path is still refused inside `bash -c "..."` or when the current folder is a subfolder
- Gates: developer pass · tester open · reviewer open · QA not started · PM merge waiting
- Open findings: P1 (PM decision before a push); 11 deferred lows
- Blockers: Lead: P1, needs the PM

## 2026-12-31 — v0.4.0 — whole-branch review: block
- Changed: the reviewer checked `main...feat/v0.4.0` at a9aaca5 (branch gate and feature security review in one pass). 0 Critical, 0 High, 3 Medium, 8 Low; no exploitable security finding. Fix round started: guard (C1, C2, C4, C5, C8) and report check, skills and docs (C3, C6, C7, D1, D2, text cuts).
- Gates: developer open (fixes) · tester open (re-check after fixes) · reviewer block · QA not started · PM merge waiting
- Open findings: Medium C1 (guard refuses deletes inside the project by absolute path), C2 (guard refuses `playwright install --dry-run`, which the skills order), C3 (report check is silent on an unfixed Medium finding); Low C4 to C8, D1, D2, P1. The reviewer agrees with deferring the 11 earlier low guard findings, listed as known gaps.
- Decisions: none. P1 (how much of the usage review may go public) needs the PM before any push.
- Blockers: Developer none · Tester none · Reviewer none · QA none · Marketer none · Lead: P1, needs the PM

## 2026-12-31 — v0.4.1 and v0.5.0 — roadmap approved
- Changed: `docs/slides/video-ideas.html` shown to the PM; roadmap written in `docs/PLAN.md`
- Decisions: PM said: "yes am happy with all three recommendations". The three: all four ideas go in v0.4.1; the overnight plan is built in v0.5.0; every new screen gets quick versions
- v0.4.1 starts after v0.4.0 is released. This is not an approval to merge, push or release
- The whole-branch review of v0.4.0 runs at a9aaca5. This entry, the plan and the slides came after it and change no product files
- Blockers: none

## 2026-12-31 — v0.4.0 guard — last tester re-check
- Changed: pass. G18, G19, G21 and G28 are fixed, checked with new variants. The deferred repros kept their assertions. 1 test added (ce8bb21) and merged
- New finding: G30 (low): a quoted `shutdown` or `reboot` that still runs now passes, for example through `trap`, a written file or a pipe to `/bin/sh`. The G18 fix caused it. v0.3.0 caught three of the twelve forms
- Decision (lead): G30 deferred — owner: developer — due 2027-01-31. `shutdown` normally needs `sudo`, which is still flagged
- Open findings: low 11 (G16, G17, G20, G22 to G27, G29, G30), all deferred to 2027-01-31
- Not covered: a live Claude Code session; Linux in this pass
- Blockers: none

## 2026-12-31 — v0.4.0 guard — small fixes before review
- Changed: G18, G19, G21 and G28 fixed and merged (af6853f). After the merge, `scripts/check.sh` ran 219 tests and passed (9 expected failures, 1 skipped)
- Developer evidence: of 888 before/after cases, 32 changed, all intended; 0 wrong answers under mawk, gawk and BusyBox
- New accepted limits: a `;` inside a quoted pip requirement and `uv pip install -p .venv` are refused; `docker exec <container> ... shutdown` is flagged even when it is only an argument
- For the reviewer: the G29 repro is skipped, not an expected failure, because its result depends on the machine's speed
- Open findings: low 10 (G16, G17, G20, G22 to G27, G29), all deferred to 2027-01-31
- Not covered: a live Claude Code session
- Blockers: none

## 2026-12-31 — v0.4.0 guard — tester re-check
- Changed: pass. G1 to G15 are fixed, checked with new variants. 16 tests added on `feat/v0.4.0-guard-tests` (69bd6aa); 12 of them are repros of new low findings
- Open findings: low 12 (G18 to G29), medium or higher none. The old guard caught G19, G22, G23, G24, G28 and most of G21; G18 is a new false alarm
- Decisions (lead): fix G18 (quoted "shutdown" is refused), G19 (some reboot and shutdown forms pass), G21 (pip installs outside the virtualenv pass) and G28 (`rm -rf` in the global npm folder passes) before the review, because they are worse than in v0.3.0 and the fixes are small. Deferred: G20, G22 to G27 and G29 — owner: developer — due 2027-01-31
- G29: input of 400,000 characters takes longer than the 10 s hook timeout, so the command would run. The guard is not a security barrier
- Not covered: a live Claude Code session; Linux in this pass (the developer checked it)
- Blockers: none

## 2026-12-30 — v0.4.0 guard — fix round 1
- Changed: G1 to G15 fixed and merged (5b1693a). The tester's repros are unchanged. After the merge, `scripts/check.sh` passed; the developer's run had 203 passing tests and 2 expected failures (G16, G17)
- Developer evidence: 700 cases gave the right answer under mawk, gawk and BusyBox. 24,000 fuzz runs missed one command, a disguised spelling (accepted limit)
- New accepted limits: `/usr/bin/pip install` by its full path is missed, as before; `source .venv/bin/activate` followed by `;` or a new line before pip is still refused; 240 KB of only backslashes took 7.4 s of the 10 s timeout
- Open findings: G16 and G17 (low), deferred to 2027-01-31. Tester re-check open
- Not covered: a live Claude Code session
- Blockers: none

## 2026-12-30 — v0.4.0 guard — tester report
- Changed: 24 tests added on `feat/v0.4.0-guard-tests` (62b1e21); 17 are repros of open bugs. Nothing returned `allow`, and who runs a command can't be faked from the command text
- Open findings: medium 3 (G1 the word "shutdown" is refused, G2 pip in a virtualenv is refused, G14 some risky spellings are missed), low 14. G3 to G11 and G13 are cases that the old guard caught
- Decisions (lead): fix G1 to G15 in one round. Deferred: G16 (more text that nothing runs is flagged) and G17 (SQL written to a file and run in the same call passes) — owner: developer — due 2027-01-31
- Not covered: a live Claude Code session; Linux (the developer checks it)
- Blockers: none

## 2026-12-30 — v0.4.0 guard — developer report
- Changed: guard built (4 commits) and merged (caadd9b). Text that is only data no longer triggers it, a command may kill its own processes, and team agents get a refusal with a safe alternative. After the merge, `scripts/check.sh` ran 176 tests and passed
- Accepted limits: it still matches text, so disguised spellings, a file written in one call and run in the next, and indirect files (Makefile, `package.json` scripts) get past it
- For the reviewer: a session that the PM starts with `--agent my-tech-team:<role>` gets refusals, not questions
- Not covered: a live Claude Code session. One earlier check run failed because `/bin/dash` crashed under load; cause unknown, not seen again
- Blockers: none

## 2026-12-30 — v0.4.0 skill text — behaviour re-test and fix round 2
- Changed: D7, R1, L10 and new tester and marketer scenarios all passed at 6069e1e, and all five report blocks are valid. Evidence: `docs/testing/results/v0.4.0.md`. F5 and F7 (low, wording) fixed and merged; `scripts/check.sh` passed on the same files
- Open findings: none
- Not covered: the new F5 and F7 wording in a scenario; plugin role agents; the guard's refusal; each scenario ran once
- For the reviewer: the six skills total 19,513 words, 10.9% more than before v0.4.0 (target: about 10%)
- Blockers: Developer (guard) waits for a permission prompt that only the PM can answer

## 2026-12-30 — v0.4.0 tools — fix round 1
- Changed: T1 to T8, F3 and the lead decisions fixed and merged (d5d85cb). After the merge, `scripts/check.sh` ran 164 tests and passed
- Open findings: none
- For the reviewer: a real `fail` block inside a quote or an outer fence is still read as quoted text, so a quoted `pass` beside it counts; `*.spec.*` also exempts names such as `openapi.spec.json`
- Not covered: the evals have not run; CI on Ubuntu has not run
- Blockers: Developer (guard) waits for a permission prompt that only the PM can answer

## 2026-12-30 — v0.4.0 tools — tester report
- Changed: tester added 40 abuse tests on `feat/v0.4.0-tests` (d067239). 141 of 150 tests pass; the 9 failures are repros of open bugs
- Open findings: medium 3 (T1 hidden submodule change, T2 report in an untagged fence is skipped, F3 test files outside the test folders make a gate stale), low 6 (T3 to T8). All sent to the developer in one round
- Decisions (lead): a `pass` can't defer a critical or high finding to a task; accepted findings and blockers on a `pass` are printed for the lead; new `--role` check
- Not covered: Windows, Linux, `claude plugin validate`, a full `scripts/check.sh` run by the tester
- Blockers: none

## 2026-12-30 — v0.4.0 skill text — developer and behaviour tester reports
- Changed: skill text built and merged (37d5716). Scenarios D1, D8, Q5, L8 and L9 passed; D7 and R1 behaved correctly but their report blocks were invalid; L10 was partial. Findings F1 (high), F2, F4 and F5 (low) fixed and merged (e22c0b1); re-test open
- Open findings: F3 (medium), moved to the tools round
- Not covered: plugin role agents, the new guard's refusal, tester and marketer report blocks, repeat runs
- Blockers: none

## 2026-12-30 — v0.4.0 tools — developer report
- Changed: `check_report.py`, `version_check.sh`, `lint_release.py` and four eval cases built and merged (b876f5e). `scripts/check.sh` passed after the merge. The eval cases have never been run
- Blockers: none

## 2026-12-30 — v0.4.0 — design approved
- Changed: the PM saw `docs/slides/agent-sdk.html` and asked for the skill changes. PM said: "lets make improvements to the current skill and then modify the software factory brief with our finding and then i will open another session to work on the app"
- Decisions: read as a yes to the eight changes in the deck, including the guard refusing in role agents. Merging PR 6, pushing and releasing are not approved
- The app itself moves to another session and repo

## 2026-12-30 — Agent SDK support — design
- Changed: design note, ADR 0001 and deck written. Size: large (new integration, new trust boundary)
- Gates: n/a — proposal only, no code
