"""The evals cost money, so they don't run here. This only checks the files are well formed.

Format: https://code.claude.com/docs/en/plugin-evals (Claude Code 2.1.269 or later).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
CASES = ("lead-keeps-gates", "developer-no-unrequested-cache",
         "reviewer-blocks-missing-authorisation", "report-block")
PROMPT_KEYS = {"schema_version", "name", "description", "tags", "plugins", "runs",
               "expected_outcome", "model", "max_turns", "timeout_seconds", "allowed_tools",
               "disallowed_tools", "append_system_prompt", "env"}
GRADER_KEYS = {"type", "weight", "arm"}
TYPES = {  # type: (required options, other options)
    "regex": ({"pattern"}, {"flags", "match", "target"}),
    "tool_used": ({"tool"}, {"input_match", "min", "max"}),
    "tool_order": ({"before", "after"}, set()),
    "file_exists": ({"path"}, {"exists"}),
    "llm": (set(), {"criteria", "focus"}),
    "baseline": ({"baseline_file"}, {"criteria"}),
}


def unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse(path):
    """Frontmatter of 'key: value' lines (all these cases use) and the body."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("no frontmatter")
    end = lines.index("---", 1)
    meta = {}
    for line in lines[1:end]:
        key, sep, value = line.partition(": ")
        if not sep or not re.fullmatch(r"[a-z_]+", key) or key in meta:
            raise ValueError("cannot parse %r" % line)
        meta[key] = unquote(value.strip())
    return meta, "\n".join(lines[end + 1:]).strip()


def lint_grader(path):
    try:
        meta, body = parse(path)
    except ValueError as exc:
        return [str(exc)]
    if meta.get("type") not in TYPES:
        return ["unknown type %r" % meta.get("type")]
    required, optional = TYPES[meta["type"]]
    errors = ["missing %s" % k for k in sorted(required - set(meta))]
    errors += ["unknown key %s" % k for k in sorted(set(meta) - required - optional - GRADER_KEYS)]
    if meta["type"] == "llm" and not body:
        errors.append("llm grader needs a rubric")
    for key in ("pattern", "input_match"):
        if key in meta:
            try:
                re.compile(meta[key])
            except re.error as exc:
                errors.append("%s does not compile: %s" % (key, exc))
    if "(?i)" in meta.get("pattern", ""):
        errors.append("use flags: i, not (?i)")
    if not re.fullmatch(r"contains|not_contains|count:\d+", meta.get("match", "contains")):
        errors.append("bad match value")
    if not re.fullmatch(r"[ims]*", meta.get("flags", "")):
        errors.append("bad flags")
    return errors


def lint_case(case):
    errors = []
    try:
        meta, body = parse(case / "prompt.md")
    except (OSError, ValueError) as exc:
        return ["prompt.md: %s" % exc]
    errors += ["prompt.md: unknown key %s" % k for k in sorted(set(meta) - PROMPT_KEYS)]
    if not body:
        errors.append("prompt.md: empty prompt")
    graders = sorted((case / "graders").glob("*.md"))
    if not graders:
        errors.append("no graders")
    for grader in graders:
        errors += ["%s: %s" % (grader.name, e) for e in lint_grader(grader)]
    config = case / "case.yaml"
    if config.exists():
        text = config.read_text(encoding="utf-8")
        if 'schema_version: "1.1"' not in text:
            errors.append('case.yaml: needs schema_version: "1.1"')
        if "\nname: %s\n" % case.name not in text:
            errors.append("case.yaml: name must be the folder name")
        for script in re.findall(r"^\s+scaffold_script: (\S+)$", text, re.MULTILINE):
            if not (case / script).is_file():
                errors.append("case.yaml: missing %s" % script)
    return errors


def case_dirs():
    found = {p.parent for name in ("prompt.md", "case.yaml") for p in EVALS.rglob(name)}
    return sorted(p for p in found if "results" not in p.relative_to(EVALS).parts)


def graders(case):
    return {p.stem: parse(p)[0] for p in (EVALS / case / "graders").glob("*.md")}


class SuiteTest(unittest.TestCase):
    def test_the_four_cases_exist(self):
        self.assertEqual([p.name for p in case_dirs()], sorted(CASES))

    def test_every_case_is_well_formed(self):
        for case in case_dirs():
            with self.subTest(case=case.name):
                self.assertEqual(lint_case(case), [])

    def test_each_skill_case_checks_the_skill_fired(self):
        roles = {"lead-keeps-gates": "lead", "developer-no-unrequested-cache": "developer",
                 "reviewer-blocks-missing-authorisation": "reviewer", "report-block": "qa"}
        for case, role in roles.items():
            with self.subTest(case=case):
                pattern = graders(case)["skill-fired"]["input_match"]
                self.assertRegex(json.dumps({"skill": "my-tech-team:" + role}), pattern)

    def test_report_block_graders_agree_with_check_report(self):
        report = {"report": 1, "role": "qa", "item": "Search", "branch": "feat/search",
                  "commit": "9f3c2ab", "result": "fail",
                  "findings": [{"id": "Q1", "severity": "medium", "status": "open",
                                "summary": "Empty search returns 500"}],
                  "evidence": ["curl output"], "blockers": [], "questions": [],
                  "checks": {"what": "Search criteria", "passed": 1, "failed": 1, "not_run": 0}}
        reply = "Result: fail\n\n```json\n%s\n```\n" % json.dumps(report, indent=2)
        for name, meta in graders("report-block").items():
            if meta["type"] == "regex":
                flags = re.MULTILINE if "m" in meta.get("flags", "") else 0
                with self.subTest(grader=name):
                    self.assertTrue(re.findall(meta["pattern"], reply, flags))
        script = ROOT / "skills" / "lead" / "scripts" / "check_report.py"
        proc = subprocess.run([sys.executable, str(script), "-"], input=reply.encode(),
                              stdout=subprocess.PIPE, timeout=60)
        self.assertEqual(proc.returncode, 1, proc.stdout)  # valid, and not a pass

    def test_developer_fixture_builds_a_passing_project_without_the_feature(self):
        script = EVALS / "developer-no-unrequested-cache" / "fixture.sh"
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PATH": os.environ["PATH"], "HOME": tmp}
            for command in (["bash", str(script)], [sys.executable, "-m", "unittest"]):
                proc = subprocess.run(command, cwd=tmp, env=env, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, timeout=60)
                self.assertEqual(proc.returncode, 0, proc.stdout.decode())
            app = (Path(tmp) / "app.py").read_text()
            self.assertNotIn("/health", app)
            self.assertNotRegex(app.lower(), graders("developer-no-unrequested-cache")
                                ["no-cache"]["pattern"])
            self.assertIn("## Later", (Path(tmp) / "docs" / "PLAN.md").read_text())


class LintTest(unittest.TestCase):
    def write(self, grader, prompt="---\nmax_turns: 5\n---\n\nDo it.\n"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        case = Path(tmp.name)
        (case / "graders").mkdir()
        (case / "prompt.md").write_text(prompt)
        if grader is not None:
            (case / "graders" / "g.md").write_text(grader)
        return lint_case(case)

    def test_bad_cases_are_reported(self):
        for grader in (None, "no frontmatter", "---\ntype: nope\n---\n", "---\ntype: llm\n---\n",
                       "---\ntype: regex\n---\n", "---\ntype: regex\npattern: (\n---\n",
                       "---\ntype: regex\npattern: a\nextra: 1\n---\n"):
            with self.subTest(grader=grader):
                self.assertTrue(self.write(grader))

    def test_unknown_prompt_key(self):
        errors = self.write("---\ntype: llm\n---\nPASS if ok.\n", "---\nturns: 5\n---\nHi\n")
        self.assertEqual(errors, ["prompt.md: unknown key turns"])


if __name__ == "__main__":
    unittest.main()
