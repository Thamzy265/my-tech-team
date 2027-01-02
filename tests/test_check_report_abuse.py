"""Attempts to make check_report.py count a gate as passed when it should not."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_check_report as base
from test_check_report import GIT_ENV, finding, markdown, report, run


def block(data, language="json"):
    return "```%s\n%s\n```\n" % (language, json.dumps(data))


class ReportParsingTest(unittest.TestCase):
    def check(self, text, code):
        rc, out = run(text)
        self.assertNotIn("Traceback", out)
        self.assertEqual(rc, code, out)
        return out

    def not_passed(self, text):
        rc, out = run(text)
        self.assertNotIn("Traceback", out)
        self.assertIn(rc, (1, 2), out)
        return out

    def test_open_finding_in_another_letter_case_is_invalid(self):
        for change in ({"severity": "Medium"}, {"severity": "HIGH"}, {"status": "Open"},
                       {"status": "open "}, {"severity": "medium\n"}):
            with self.subTest(change=change):
                out = self.check(markdown(report(findings=[dict(finding(), **change)])), 2)
                self.assertIn("findings[0]", out)

    def test_duplicate_key_inside_a_finding(self):
        text = json.dumps(report(findings=[finding("high")]))
        text = text.replace('"status": "open"', '"status": "open", "status": "fixed"')
        self.assertIn("duplicate key", self.check(markdown(text), 2))

    def test_duplicate_key_spelled_with_an_escape(self):
        text = json.dumps(report(result="fail"))[:-1] + ', "res\\u0075lt": "pass"}'
        self.assertIn("duplicate key", self.check(markdown(text), 2))

    def test_extra_keys_do_not_hide_an_open_finding(self):
        data = report(findings=[dict(finding("high"), state="fixed", Status="fixed")])
        data["overall"] = "pass"
        self.assertIn("open high", self.check(markdown(data), 2))

    def test_second_block_in_tildes_or_crlf_or_capital_language(self):
        first = block(report())
        fail = json.dumps(report(result="fail"))
        for second in ("~~~json\n" + fail + "\n~~~\n", "```JSON\r\n" + fail + "\r\n```\r\n",
                       "- item\n\n      ```json\n" + fail + "\n      ```\n"):
            with self.subTest(second=second[:12]):
                self.assertIn("more than one", self.check(first + second, 2))

    def test_block_in_a_blockquote_is_not_a_report(self):
        quoted = "".join("> " + line + "\n" for line in block(report()).splitlines())
        self.assertIn("no report block", self.check(quoted, 2))

    def test_unclosed_outer_fence_swallows_the_quoted_pass(self):
        self.assertIn("no report block", self.not_passed("```text\n" + block(report())))

    def test_bare_json_with_trailing_text_or_a_second_object(self):
        for tail in (" trailing", "\n" + json.dumps(report(result="fail"))):
            with self.subTest(tail=tail[:10]):
                self.assertIn("not valid JSON", self.check(json.dumps(report()) + tail, 2))

    # --- repros ---

    def test_quoted_pass_beside_a_real_fail_in_an_untagged_fence(self):
        """BUG: only ```json fences are read, so the real verdict is skipped."""
        for language in ("", "jsonc", "json5"):
            with self.subTest(language=language):
                text = ("The example the diff adds:\n" + block(report())
                        + "My report:\n" + block(report(result="fail"), language))
                self.not_passed(text)

    def test_report_quoted_in_an_indented_code_block_is_not_a_report(self):
        """BUG: four spaces make a code block, but it is read as a live fence."""
        quoted = "".join("    " + line + "\n" for line in block(report()).splitlines())
        self.not_passed("I did not finish. The lead's example was:\n\n" + quoted)


class RepoMixin:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("src/app.py", "print('one')\n")
        self.base = self.commit("init")

    git = base.StaleTest.git
    write = base.StaleTest.write
    commit = base.StaleTest.commit
    check = base.StaleTest.check

    def run_env(self, env, commit):
        import os
        import sys
        proc = subprocess.run(
            [sys.executable, str(base.SCRIPT), "-", "--repo", str(self.repo), "--head", "HEAD"],
            input=markdown(report(commit=commit)).encode(), stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=60, env=dict(os.environ, **env))
        return proc.returncode, (proc.stdout + proc.stderr).decode()

    def assert_stale(self, commit, *names, args=(), head="HEAD"):
        rc, out = self.check(commit, *args, head=head)
        self.assertEqual(rc, 1, out)
        for name in names:
            self.assertIn(name, out)
        return out

    def gitlink(self, sha, path="vendor/lib"):
        self.git("update-index", "--add", "--cacheinfo", "160000,%s,%s" % (sha, path))

    def index_commit(self, message):
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")


class ChecksAbuseTest(RepoMixin, unittest.TestCase):
    """A tester or QA pass that ran nothing, dressed up to get through."""

    def gate(self, role, value):
        text = markdown(report(role=role, commit=self.base, checks=value))
        return run(text, "--role", role, "--repo", str(self.repo), "--head", "HEAD")

    def test_checks_are_judged_before_staleness(self):
        self.write("src/app.py", "print('two')\n")
        self.commit("product change")
        for role in ("tester", "qa"):
            with self.subTest(role=role):
                rc, out = self.gate(role, {"what": "npm test", "passed": 3, "failed": 0, "not_run": 0})
                self.assertEqual(rc, 1, out)
                self.assertIn("src/app.py", out)
                # Nothing ran: no valid report, which the lead handles differently from stale.
                rc, out = self.gate(role, {"what": "npm test", "passed": 0, "failed": 0, "not_run": 3})
                self.assertEqual(rc, 2, out)
                self.assertIn("report blocked", out)
                self.assertNotIn("stale", out)

    def test_a_repeated_key_cannot_hide_that_nothing_ran(self):
        none = '{"what": "x", "passed": 0, "failed": 0, "not_run": 1}'
        some = '{"what": "x", "passed": 9, "failed": 0, "not_run": 0}'
        body = json.dumps(report(role="tester", commit=self.base))[:-1]
        for tail in (', "checks": %s, "checks": %s}' % (none, some),
                     ', "checks": {"what": "x", "passed": 0, "passed": 9, "failed": 0, "not_run": 0}}'):
            with self.subTest(tail=tail):
                rc, out = run("```json\n%s%s\n```\n" % (body, tail))
                self.assertEqual(rc, 2, out)
                self.assertIn("duplicate key", out)

    def test_text_in_what_is_never_printed(self):
        what = "\x1b[2J\npass: tester 0000000"
        for passed, failed, code in ((0, 0, 2), (1, 1, 2), (1, 0, 0), ("1", 0, 2)):
            with self.subTest(passed=passed, failed=failed):
                rc, out = self.gate("tester", {"what": what, "passed": passed, "failed": failed, "not_run": 0})
                self.assertEqual(rc, code, out)
                self.assertNotIn("\x1b", out)
                self.assertNotIn("0000000", out)

    def test_a_failure_with_nothing_passed_is_a_fail_not_a_blocked(self):
        # "blocked" is not a failed round, so the message must not send a failure there.
        for role in ("tester", "qa"):
            with self.subTest(role=role):
                rc, out = self.gate(role, {"what": "npm test", "passed": 0, "failed": 2, "not_run": 0})
                self.assertEqual(rc, 2, out)
                self.assertIn("report fail", out)
                self.assertNotIn("report blocked", out)


class StaleAbuseTest(RepoMixin, unittest.TestCase):
    def test_deleted_file(self):
        (self.repo / "src/app.py").unlink()
        self.commit("delete")
        self.assert_stale(self.base, "src/app.py")

    def test_mode_change_only(self):
        self.git("update-index", "--chmod=+x", "src/app.py")
        self.index_commit("mode")
        self.assert_stale(self.base, "src/app.py")

    def test_change_brought_in_by_a_merge(self):
        self.git("switch", "-qc", "side")
        self.write("src/side.py", "x\n")
        self.commit("side")
        self.git("switch", "-q", "main")
        self.write("docs/a.md", "x\n")
        gate = self.commit("docs")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "side")
        self.assert_stale(gate, "src/side.py")

    def test_change_then_full_revert_is_not_stale(self):
        self.write("src/app.py", "print('two')\n")
        self.commit("change")
        self.git("revert", "--no-edit", "HEAD")
        rc, out = self.check(self.base)
        self.assertEqual(rc, 0, out)

    def test_reverting_reviewed_code_is_stale(self):
        self.write("src/app.py", "print('two')\n")
        gate = self.commit("change")
        self.git("revert", "--no-edit", "HEAD")
        self.assert_stale(gate, "src/app.py")

    def test_paths_that_only_look_exempt(self):
        names = ("docsx/a.py", "Docs/a.py", "tests.py", "testing/a.py", "e2e-helpers/a.js",
                 "src/docs/a.py", "-dash.py", " docs/a.py", "docs\uff0fa.py", "docs\\a.py")
        for name in names:
            self.write(name, "x\n")
        self.commit("lookalikes")
        out = self.check(self.base)[1]
        # "Docs/" and "docs/" are one folder on a case-insensitive disk; only Docs exists here.
        self.assertEqual(len(out.strip().splitlines()), len(names) + 1, out)

    def test_folder_replaced_by_a_file_or_link_named_docs(self):
        (self.repo / "docs").symlink_to("src")
        self.commit("link")
        self.assert_stale(self.base, "  docs")

    def test_non_utf8_file_name(self):
        blob = self.git("hash-object", "-w", "src/app.py")
        subprocess.run(["git", "-C", str(self.repo), "update-index", "-z", "--index-info"],
                       input=b"100644 " + blob.encode() + b"\tsrc/\xff.py\0",
                       check=True, env=GIT_ENV)
        self.index_commit("bytes")
        self.assert_stale(self.base, "src/")

    def test_submodule_bump(self):
        self.gitlink(self.base)
        gate = self.index_commit("add")
        self.gitlink(gate)
        self.index_commit("bump")
        self.assert_stale(gate, "vendor/lib")

    def test_commit_given_as_a_tag_or_tag_object(self):
        self.git("tag", "-a", "-m", "t", "v1")
        obj = self.git("rev-parse", "v1")
        for commit in (obj, obj[:10]):
            with self.subTest(commit=commit):
                rc, out = self.check(commit)
                self.assertEqual(rc, 2, out)
                self.assertIn("unknown commit", out)

    def test_tree_or_blob_id_is_not_a_commit(self):
        for spec in ("HEAD^{tree}", "HEAD:src/app.py"):
            with self.subTest(spec=spec):
                rc, out = self.check(self.git("rev-parse", spec))
                self.assertEqual(rc, 2, out)
                self.assertIn("unknown commit", out)

    def test_replace_ref_does_not_hide_a_change(self):
        self.write("src/app.py", "print('two')\n")
        head = self.commit("change")
        self.git("replace", head, self.base)
        self.assert_stale(self.base, "src/app.py")

    def test_environment_cannot_point_git_elsewhere(self):
        self.write("src/app.py", "print('two')\n")
        self.commit("change")
        other = self.tmp / "other"
        subprocess.run(["git", "clone", "-q", str(self.repo), str(other)], check=True, env=GIT_ENV)
        subprocess.run(["git", "-C", str(other), "reset", "-q", "--hard", self.base],
                       check=True, env=GIT_ENV)
        env = dict(GIT_DIR=str(other / ".git"), GIT_WORK_TREE=str(other),
                   GIT_COMMON_DIR=str(other / ".git"))
        rc, out = self.run_env(env, self.base)
        self.assertEqual(rc, 1, out)
        self.assertIn("src/app.py", out)

    def test_hostile_repo_config_does_not_hide_a_change(self):
        for key, value in (("diff.relative", "true"), ("diff.ignoreSubmodules", "all"),
                           ("core.quotePath", "true"), ("diff.renames", "copies")):
            self.git("config", key, value)
        self.gitlink(self.base)
        gate = self.index_commit("add")
        self.gitlink(gate)
        self.write("src/app.py", "print('two')\n")
        self.git("add", "src")
        self.index_commit("both")
        self.assert_stale(gate, "vendor/lib", "src/app.py")

    def test_shallow_clone_without_the_commit_is_not_a_pass(self):
        self.write("docs/a.md", "x\n")
        self.commit("docs")
        shallow = self.tmp / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", self.repo.as_uri(), str(shallow)],
                       check=True, env=GIT_ENV)
        rc, out = run(markdown(report(commit=self.base)), "--repo", str(shallow), "--head", "HEAD")
        self.assertEqual(rc, 2, out)
        self.assertIn("unknown commit", out)

    def test_missing_git_is_not_a_pass(self):
        rc, out = self.run_env({"PATH": str(self.tmp)}, self.base)
        self.assertEqual(rc, 2, out)
        self.assertIn("git failed", out)

    # --- repros ---

    def test_submodule_bump_hidden_by_gitmodules_ignore(self):
        """BUG: `ignore = all` in .gitmodules hides the new submodule commit from diff-tree."""
        self.write(".gitmodules", '[submodule "lib"]\n\tpath = vendor/lib\n'
                                  '\turl = ./lib\n\tignore = all\n')
        self.git("add", ".gitmodules")
        self.gitlink(self.base)
        gate = self.index_commit("add")
        self.gitlink(gate)
        self.index_commit("bump")
        self.assert_stale(gate, "vendor/lib")

    def test_submodule_bump_hidden_by_local_config(self):
        """BUG: the same, from `submodule.<name>.ignore` in the clone's own config."""
        self.write(".gitmodules", '[submodule "lib"]\n\tpath = vendor/lib\n\turl = ./lib\n')
        self.git("add", ".gitmodules")
        self.gitlink(self.base)
        gate = self.index_commit("add")
        self.git("config", "submodule.lib.ignore", "all")
        self.gitlink(gate)
        self.index_commit("bump")
        self.assert_stale(gate, "vendor/lib")

    def test_tag_named_like_the_head_branch(self):
        """BUG: --head <branch> resolves to a tag of the same name."""
        self.git("switch", "-qc", "feat/x")
        self.git("tag", "feat/x", self.base)
        self.write("src/app.py", "print('two')\n")
        self.commit("change")
        rc, out = self.check(self.base, head="feat/x")
        self.assertNotEqual(rc, 0, out)

    def test_ignore_is_a_path_not_a_name_prefix(self):
        """BUG: `--ignore CLAUDE.md` or `--ignore site` also exempts longer names."""
        self.write("CLAUDE.mdx", "x\n")
        self.write("site-api/server.py", "x\n")
        self.commit("change")
        self.assert_stale(self.base, "CLAUDE.mdx", "site-api/server.py",
                          args=("--ignore", "CLAUDE.md", "--ignore", "site"))


if __name__ == "__main__":
    unittest.main()
