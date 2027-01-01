import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "lead" / "scripts" / "check_report.py"
GIT_ENV = dict(
    os.environ,
    GIT_CONFIG_GLOBAL=os.devnull,
    GIT_CONFIG_NOSYSTEM="1",
    GIT_AUTHOR_NAME="t",
    GIT_AUTHOR_EMAIL="t@example.test",
    GIT_COMMITTER_NAME="t",
    GIT_COMMITTER_EMAIL="t@example.test",
)


def report(**changes):
    data = {
        "report": 1,
        "role": "reviewer",
        "item": "M4.2 invoice filter",
        "branch": "feat/invoice-filter",
        "commit": "9f3c2ab",
        "result": "pass",
        "findings": [],
        "evidence": ["docs/qa/M4.md#1"],
        "blockers": [],
        "questions": [],
    }
    data.update(changes)
    return data


def finding(severity="medium", status="open"):
    return {"id": "C1", "severity": severity, "status": status, "summary": "Bad date crashes"}


def markdown(data):
    text = data if isinstance(data, str) else json.dumps(data, indent=2)
    return "Verdict: fine\n\n```json\n" + text + "\n```\n"


def run(text, *args):
    if isinstance(text, str):
        text = text.encode()
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "-"] + list(args),
        input=text, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60, env=GIT_ENV,
    )
    out = proc.stdout.decode() + proc.stderr.decode()
    return proc.returncode, out


class FormatTest(unittest.TestCase):
    def check(self, text, code, needle=""):
        rc, out = run(text)
        self.assertNotIn("Traceback", out)
        self.assertEqual(rc, code, out)
        self.assertIn(needle, out)
        return out

    def test_valid_markdown_pass(self):
        self.check(markdown(report()), 0)

    def test_valid_plain_json(self):
        self.check(json.dumps(report()), 0)

    def test_reads_a_file_argument(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.md"
            path.write_text(markdown(report()))
            proc = subprocess.run([sys.executable, str(SCRIPT), str(path)],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_missing_file(self):
        proc = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent/r.md"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        self.assertEqual(proc.returncode, 2)
        self.assertNotIn(b"Traceback", proc.stderr)

    def test_fail_and_blocked_exit_1(self):
        self.check(markdown(report(result="fail", findings=[finding()])), 1, "fail")
        self.check(markdown(report(result="blocked")), 1, "blocked")

    def test_no_block(self):
        self.check("Tests pass, all good.\n", 2, "no report block")

    def test_other_json_blocks_are_ignored(self):
        self.check("```json\n{\"a\": 1}\n```\n" + markdown(report()), 0)

    def test_two_report_blocks(self):
        text = markdown(report()) + markdown(report(result="fail"))
        self.check(text, 2, "more than one report block")

    def test_report_quoted_inside_an_outer_fence_is_not_a_block(self):
        self.check("````markdown\n" + markdown(report()) + "````\n", 2, "no report block")

    def test_broken_report_json(self):
        self.check(markdown('{"report": 1,'), 2, "not valid JSON")

    def test_broken_second_report_is_not_ignored(self):
        self.check(markdown(report()) + markdown('{"report": 1, "result": "fail",}'), 2)

    def test_unclosed_fence(self):
        self.check("```json\n" + json.dumps(report()), 2, "not closed")

    def test_duplicate_key(self):
        text = json.dumps(report())[:-1] + ', "result": "fail"}'
        self.check(markdown(text), 2, "duplicate key")

    def test_one_line_per_problem(self):
        data = report(role="boss", result="ok")
        del data["evidence"]
        out = self.check(markdown(data), 2)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 3, out)

    def test_each_field_is_checked(self):
        bad = {
            "report": True, "role": "lead", "item": "", "branch": 3, "commit": "zzz",
            "result": "PASS", "findings": {}, "evidence": [1], "blockers": [{"what": "x"}],
            "questions": [{"question": "q?", "options": ["one"], "recommendation": "one"}],
        }
        for key, value in bad.items():
            with self.subTest(key=key):
                self.check(markdown(report(**{key: value})), 2, key)
            with self.subTest(missing=key):
                data = report()
                del data[key]
                self.check(markdown(data), 2, key)

    def test_bad_finding_values(self):
        for bad in (finding("blocker"), finding(status="wontfix"), "C1", {"id": "C1"},
                    dict(finding(), severity=["high"])):
            with self.subTest(bad=bad):
                self.check(markdown(report(result="fail", findings=[bad])), 2, "findings[0]")

    def test_pass_with_open_medium_or_higher_is_invalid(self):
        for severity in ("critical", "high", "medium"):
            with self.subTest(severity=severity):
                self.check(markdown(report(findings=[finding(severity)])), 2, "open")

    def test_pass_with_low_or_closed_findings(self):
        findings = [finding("low"), finding("high", "fixed"), finding("medium", "accepted")]
        self.check(markdown(report(findings=findings)), 0)

    def test_commit_values(self):
        for bad in ("abc123", "a" * 41, "--upload-pack=x", "-9f3c2ab", "9f3c2ab\n", "HEAD"):
            with self.subTest(bad=bad):
                self.check(markdown(report(commit=bad)), 2, "commit")

    def test_null_commit_only_for_roles_with_a_no_code_job(self):
        for role, code in (("marketer", 0), ("tester", 0), ("qa", 0),
                           ("developer", 2), ("reviewer", 2)):
            with self.subTest(role=role):
                self.check(markdown(report(role=role, commit=None)), code)

    def test_deeply_nested_json(self):
        deep = "[" * 100000 + "]" * 100000
        self.check(markdown('{"report": 1, "x": ' + deep + "}"), 2)
        self.check('{"report": 1, "x": ' + deep + "}", 2)

    def test_huge_input(self):
        self.check("x" * (3 * 1024 * 1024), 2, "too large")

    def test_huge_number(self):
        rc, out = run(markdown('{"report": ' + "9" * 100000 + "}"))
        self.assertEqual(rc, 2, out)
        self.assertNotIn("Traceback", out)

    def test_not_utf8_and_control_characters(self):
        self.check(b"\xff\xfe\x00", 2)
        out = self.check(markdown(report(result="\x1b[2J\ud800")), 2, "result")
        self.assertNotIn("\x1b", out)

    def test_usage_errors(self):
        for args in (("--head", "main"), ("--repo", "."),
                     ("--repo", ".", "--head", "HEAD", "--ignore", "")):
            with self.subTest(args=args):
                rc, out = run(markdown(report()), *args)
                self.assertEqual(rc, 2, out)
                self.assertNotIn("Traceback", out)

    def test_pass_cannot_defer_a_critical_or_high_finding(self):
        for severity in ("critical", "high"):
            with self.subTest(severity=severity):
                self.check(markdown(report(findings=[finding(severity, "task")])), 2,
                           "only medium or low")

    def test_pass_with_a_task_for_medium_or_low(self):
        findings = [finding("medium", "task"), dict(finding("low", "task"), id="L1")]
        out = self.check(markdown(report(findings=findings)), 0)
        lines = [l for l in out.splitlines() if l.startswith("confirm:")]
        self.assertEqual(len(lines), 1, out)
        self.assertIn("C1", lines[0])
        self.assertIn("dated line in the project's plan", lines[0])

    def test_no_change_needed_findings_are_listed_for_the_lead_to_check(self):
        findings = [dict(finding(severity, "no_change_needed"), id=name) for severity, name in
                    (("critical", "C1"), ("high", "H1"), ("medium", "M1"), ("low", "L1"))]
        findings.append(dict(finding("high", "fixed"), id="H2"))
        out = self.check(markdown(report(findings=findings)), 0)
        lines = [l for l in out.splitlines() if l.startswith("confirm:")]
        self.assertEqual(len(lines), 3, out)
        for line, name in zip(lines, ("C1", "H1", "M1")):
            self.assertIn(name, line)
            self.assertIn("reason", line)
        self.assertNotIn("L1", out)
        self.assertNotIn("H2", out)

    def test_accepted_findings_are_listed_for_the_lead_to_confirm(self):
        findings = [dict(finding(severity, "accepted"), id=name) for severity, name in
                    (("critical", "C1"), ("high", "H1"), ("medium", "M1"), ("low", "L1"))]
        out = self.check(markdown(report(findings=findings)), 0)
        lines = [l for l in out.splitlines() if "docs/status.md" in l]
        self.assertEqual(len(lines), 3, out)
        for line, name in zip(lines, ("C1", "H1", "M1")):
            self.assertIn(name, line)
        self.assertNotIn("L1", out)

    def test_blockers_on_a_pass_are_listed(self):
        blockers = [{"what": what, "who": "pm", "need": "A yes", "impact": "Not run"}
                    for what in ("No card", "No phone\nstale: none")]
        out = self.check(markdown(report(blockers=blockers)), 0)
        lines = [l for l in out.splitlines() if l.startswith("blocker")]
        self.assertEqual(len(lines), 2, out)
        self.assertIn("No card", lines[0])
        self.assertEqual(len(out.strip().splitlines()), 3, out)

    def test_role_option(self):
        rc, out = run(markdown(report()), "--role", "reviewer")
        self.assertEqual(rc, 0, out)
        for args in (("--role", "tester"), ("--role", "boss")):
            with self.subTest(args=args):
                rc, out = run(markdown(report()), *args)
                self.assertEqual(rc, 2, out)
                self.assertIn("role", out)

    def test_a_single_report_outside_a_json_fence_says_why(self):
        data = json.dumps(report())
        for text in ("```\n%s\n```\n" % data, "```jsonc\n// mine\n%s\n```\n" % data,
                     "    ```json\n    %s\n    ```\n" % data):
            with self.subTest(text=text[:10]):
                self.check(text, 2, "```json fence")

    def test_code_quoting_the_report_key_is_not_a_second_report(self):
        for text in ('```diff\n+    "report": 1,\n```\n', '```python\nreport: int = 1\n```\n'):
            with self.subTest(text=text[:10]):
                self.check(text + markdown(report()), 0)

    def test_stray_indented_fence_does_not_swallow_a_real_report(self):
        text = markdown(report()) + "    ```\n\n" + markdown(report(result="fail"))
        self.check(text, 2, "more than one")


def checks(**changes):
    return dict({"what": "npm test", "passed": 12, "failed": 0, "not_run": 0}, **changes)


class ChecksTest(unittest.TestCase):
    """A tester or QA pass on a commit must say what ran (docs/design/v0.4.0.md, checks)."""

    def check(self, code, needle="", args=(), **changes):
        rc, out = run(markdown(report(**changes)), *args)
        self.assertNotIn("Traceback", out)
        self.assertEqual(rc, code, out)
        self.assertIn(needle, out)
        return out

    def refused(self, needle, **changes):
        for role in ("tester", "qa"):
            with self.subTest(role=role, **changes):
                out = self.check(2, needle, role=role, **changes)
                self.assertEqual(len(out.strip().splitlines()), 1, out)

    def test_a_pass_on_a_commit_without_checks_is_refused(self):
        self.refused("report blocked")
        self.refused("report blocked", checks=None)

    def test_a_pass_with_nothing_passed_is_refused(self):
        self.refused("report blocked", checks=checks(passed=0))
        self.refused("report blocked", checks=checks(passed=0, not_run=12))

    def test_a_pass_with_a_failed_check_is_refused(self):
        self.refused("report fail", checks=checks(failed=1))

    def test_a_pass_with_checks_that_passed_is_valid(self):
        for role in ("tester", "qa"):
            for value in (checks(), checks(passed=1, not_run=7)):
                with self.subTest(role=role, checks=value):
                    self.check(0, role=role, checks=value)

    def test_a_bad_shape_is_refused_for_every_role_and_result(self):
        missing = checks()
        del missing["not_run"]
        bad = [missing, checks(passed=-1), checks(failed=True), checks(passed=True),
               checks(passed=1.0), checks(not_run="0"), checks(failed=None), checks(what=""),
               checks(what=3), [checks()], [], "12 passed", 0, False, {}]
        for value in bad:
            for role, result, commit in (("tester", "pass", "9f3c2ab"), ("qa", "blocked", "9f3c2ab"),
                                         ("developer", "fail", "9f3c2ab"), ("qa", "pass", None)):
                with self.subTest(checks=value, role=role, result=result):
                    self.check(2, "checks", role=role, result=result, commit=commit, checks=value)

    def test_a_result_that_is_not_pass_needs_no_checks(self):
        for role in ("tester", "qa"):
            for result in ("fail", "blocked"):
                for changes in ({}, {"checks": None}, {"checks": checks(passed=0, failed=3)}):
                    with self.subTest(role=role, result=result, **changes):
                        self.check(1, "not passed", role=role, result=result, **changes)

    def test_a_pass_without_a_commit_needs_no_checks_and_is_still_stale(self):
        for role in ("tester", "qa"):
            with self.subTest(role=role):
                self.check(0, role=role, commit=None)
                self.check(1, "no commit", role=role, commit=None,
                           args=("--repo", str(SCRIPT.parents[3]), "--head", "HEAD"))

    def test_no_pass_may_have_a_failed_check(self):
        cases = [(role, "9f3c2ab") for role in ("developer", "tester", "reviewer", "qa", "marketer")]
        cases += [(role, None) for role in ("marketer", "tester", "qa")]
        for role, commit in cases:
            with self.subTest(role=role, commit=commit):
                self.check(2, "report fail", role=role, commit=commit, checks=checks(failed=1))
                self.check(0, role=role, commit=commit, checks=checks())

    def test_other_roles_need_no_checks(self):
        for role in ("developer", "reviewer", "marketer"):
            with self.subTest(role=role):
                self.check(0, role=role)


class StaleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.write("src/app.py", "print('one')\n" * 20)
        self.base = self.commit("init")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.repo)] + list(args), check=True,
                              stdout=subprocess.PIPE, env=GIT_ENV).stdout.decode().strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def check(self, commit, *args, head="HEAD"):
        text = markdown(report(commit=commit))
        rc, out = run(text, "--repo", str(self.repo), "--head", head, *args)
        self.assertNotIn("Traceback", out)
        return rc, out

    def test_commit_is_head(self):
        rc, out = self.check(self.base)
        self.assertEqual(rc, 0, out)
        rc, out = self.check(self.base[:7].upper())
        self.assertEqual(rc, 0, out)

    def test_docs_and_test_changes_are_fine(self):
        for name in ("docs/a.md", "tests/t.py", "test/t.py", "e2e/t.ts"):
            self.write(name, "x\n")
        self.commit("tests")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 0, out)

    def test_code_change_is_stale_and_listed(self):
        self.write("src/app.py", "print('two')\n")
        self.write("web/docs/a.md", "x\n")
        self.write("docs.py", "x\n")
        self.commit("change")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 1, out)
        for name in ("src/app.py", "web/docs/a.md", "docs.py"):
            self.assertIn(name, out)

    def test_ignore_a_file_or_a_folder(self):
        self.write("web/gen/a.py", "x\n")
        self.write("CLAUDE.md", "x\n")
        self.commit("change")
        rc, out = self.check(self.base, "--ignore", "web/gen/", "--ignore", "CLAUDE.md")
        self.assertEqual(rc, 0, out)
        rc, out = self.check(self.base, "--ignore", "web/gen", "--ignore", "CLAUDE.md")
        self.assertEqual(rc, 1, out)
        self.assertIn("web/gen/a.py", out)

    def test_test_files_and_folders_at_any_depth_are_exempt(self):
        for name in ("test_app.py", "src/test_db.py", "pkg/db_test.go", "web/a.test.tsx",
                     "web/a.spec.js", "web/tests/t.py", "a/b/test/t.py", "app/e2e/x.ts",
                     "src/__tests__/x.js", "__tests__/y.js"):
            self.write(name, "x\n")
        self.commit("tests")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 0, out)

    def test_maestro_flows_and_playwright_config_are_exempt(self):
        for name in (".maestro/login.yaml", "app/.maestro/flows/pay.yaml", "playwright.config.ts",
                     "web/playwright.config.mjs", "foo.spec.ts", "foo_test.go", "foo_test.dart",
                     "test_foo.py"):
            self.write(name, "x\n")
        self.commit("tests")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 0, out)

    def test_test_like_names_that_are_not_code_are_production(self):
        names = ("openapi.spec.yaml", "load_test.sql", "ab_test.yml", "api.test.json",
                 ".maestro", "myplaywright.config.ts")
        for name in names:
            self.write(name, "x\n")
        self.commit("data")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 1, out)
        self.assertEqual(sorted(l.strip() for l in out.strip().splitlines()[1:]), sorted(names))

    def test_lookalikes_of_tests_are_production_code(self):
        names = ("latest.py", "contest.py", "testimonials/a.js", "src/testing/a.py",
                 "test_data.json", "attest_.py", "a.tests.js", "spec/a.rb", "src/tests",
                 "specimen.ts", "__tests__.py", "my_tests/a.py")
        for name in names:
            self.write(name, "x\n")
        self.commit("lookalikes")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 1, out)
        self.assertEqual(sorted(l.strip() for l in out.strip().splitlines()[1:]), sorted(names))

    def test_renaming_code_into_tests_is_stale(self):
        (self.repo / "tests").mkdir()
        self.git("mv", "src/app.py", "tests/app.py")
        self.commit("move")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 1, out)
        self.assertIn("src/app.py", out)

    def test_odd_file_names_are_escaped(self):
        self.write("src/caf\u00e9\nx.py", "x\n")
        self.commit("odd")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 1, out)
        self.assertEqual(len([l for l in out.splitlines() if "x.py" in l]), 1, out)

    def test_not_an_ancestor(self):
        self.git("switch", "-qc", "other")
        self.write("docs/a.md", "x\n")
        other = self.commit("other")
        self.git("switch", "-q", "main")
        self.write("docs/b.md", "x\n")
        self.commit("main")
        rc, out = self.check(other, head="main")
        self.assertEqual(rc, 1, out)
        self.assertIn("not an ancestor", out)

    def test_unknown_commit(self):
        rc, out = self.check("0123456789")
        self.assertEqual(rc, 2, out)
        self.assertIn("unknown commit", out)

    def test_a_branch_named_like_a_commit_is_not_a_commit(self):
        self.git("branch", "deadbee1")
        rc, out = self.check("deadbee1")
        self.assertEqual(rc, 2, out)

    def test_a_report_that_is_not_a_pass_needs_no_head_or_repo(self):
        for result in ("fail", "blocked"):
            for repo, head in ((str(self.repo), "feat/not-yet"),
                               (str(self.repo / "nowhere"), "HEAD")):
                with self.subTest(result=result, repo=repo, head=head):
                    text = markdown(report(result=result, commit=self.base))
                    rc, out = run(text, "--repo", repo, "--head", head)
                    self.assertEqual(rc, 1, out)
                    self.assertIn("result is " + result, out)
        rc, out = run(markdown('{"report": 1,'), "--repo", str(self.repo), "--head", "feat/not-yet")
        self.assertEqual(rc, 2, out)

    def test_unknown_head_and_option_like_head(self):
        for head in ("nope", "--upload-pack=touch pwned"):
            with self.subTest(head=head):
                rc, out = run(markdown(report(commit=self.base)), "--repo", str(self.repo),
                              "--head=" + head)
                self.assertEqual(rc, 2, out)
                self.assertNotIn("Traceback", out)

    def test_not_a_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, out = run(markdown(report()), "--repo", tmp, "--head", "HEAD")
            self.assertEqual(rc, 2, out)

    def test_null_commit_cannot_pass_a_gate(self):
        rc, out = run(markdown(report(role="qa", commit=None)),
                      "--repo", str(self.repo), "--head", "HEAD")
        self.assertEqual(rc, 1, out)
        self.assertIn("no commit", out)


if __name__ == "__main__":
    unittest.main()
