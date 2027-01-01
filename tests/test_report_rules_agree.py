"""The skill lint and check_report.py describe one report block. They should agree."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "lead" / "scripts"))
import check_report  # noqa: E402
import lint_skills  # noqa: E402

ROLES = ("developer", "tester", "reviewer", "qa", "marketer")
GOOD = {
    "report": 1, "role": "tester", "item": "M1.1 demo", "branch": "feat/demo", "commit": "9f3c2ab",
    "result": "fail",
    "findings": [{"id": "T1", "severity": "medium", "status": "open", "summary": "Demo"}],
    "evidence": ["tests/test_demo.py"],
    "blockers": [{"what": "No card", "who": "pm", "need": "An account", "impact": "Not run"}],
    "questions": [{"question": "Show it?", "options": ["Yes", "No"], "recommendation": "No"}],
    "checks": {"what": "npm test", "passed": 3, "failed": 1, "not_run": 0},
}


def lint(data_or_text, role="tester"):
    text = data_or_text if isinstance(data_or_text, str) else json.dumps(data_or_text)
    return lint_skills.lint_report_block(role, "```json\n" + text + "\n```\n")


def checker_accepts(text):
    try:
        check_report.validate(check_report.find_report("```json\n" + text + "\n```\n"))
    except check_report.Invalid:
        return False
    return True


def with_(path, value):
    data = copy.deepcopy(GOOD)
    target = data
    for step in path[:-1]:
        target = target[step]
    target[path[-1]] = value
    return data


class ShippedExamplesTest(unittest.TestCase):
    def test_every_role_skill_example_is_valid_to_the_checker(self):
        for role in ROLES:
            with self.subTest(role=role):
                text = (ROOT / "skills" / role / "SKILL.md").read_text(encoding="utf-8")
                data = check_report.find_report(text)
                check_report.validate(data)
                self.assertEqual(data["role"], role)


class AgreementTest(unittest.TestCase):
    def test_both_reject(self):
        cases = {
            "severity case": with_(("findings", 0, "severity"), "Medium"),
            "status": with_(("findings", 0, "status"), "wontfix"),
            "result": with_(("result",), "PASS"),
            "pass with open medium": with_(("result",), "pass"),
            "commit": with_(("commit",), "main"),
            "five options": with_(("questions", 0, "options"), list("abcde")),
            "checks count true": with_(("checks", "passed"), True),
            "checks count negative": with_(("checks", "not_run"), -1),
            "checks not an object": with_(("checks",), []),
        }
        for name, data in cases.items():
            with self.subTest(case=name):
                self.assertFalse(checker_accepts(json.dumps(data)))
                self.assertTrue(lint(data))

    def test_lint_rejects_what_the_checker_rejects(self):
        """BUG: the lint lets through example blocks that check_report.py calls invalid."""
        cases = {
            "report true": with_(("report",), True),
            "report 1.0": with_(("report",), 1.0),
            "empty item": with_(("item",), ""),
            "numeric branch": with_(("branch",), 3),
            "empty finding summary": with_(("findings", 0, "summary"), ""),
            "numeric finding id": with_(("findings", 0, "id"), 1),
            "empty evidence entry": with_(("evidence",), [""]),
            "empty blocker need": with_(("blockers", 0, "need"), ""),
            "numeric options": with_(("questions", 0, "options"), [1, 2]),
            "empty recommendation": with_(("questions", 0, "recommendation"), ""),
        }
        texts = {name: json.dumps(data) for name, data in cases.items()}
        texts["duplicate key"] = json.dumps(GOOD)[:-1] + ', "result": "fail"}'
        for name, text in texts.items():
            with self.subTest(case=name):
                self.assertFalse(checker_accepts(text), "checker should reject")
                self.assertTrue(lint(text), "lint accepted it")


if __name__ == "__main__":
    unittest.main()
