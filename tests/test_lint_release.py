import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import lint_release  # noqa: E402

CHANGELOG = """# Changelog

## [Unreleased]

## [0.3.1] - 2026-12-01

## [0.3.0] - 2026-10-22
"""


class LintReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / ".claude-plugin").mkdir()
        self.write()

    def write(self, plugin="0.3.1", market="0.3.1", changelog=CHANGELOG):
        folder = self.root / ".claude-plugin"
        (folder / "plugin.json").write_text(json.dumps({"name": "p", "version": plugin}))
        (folder / "marketplace.json").write_text(json.dumps(
            {"plugins": [{"name": "other", "version": "9.9.9"}, {"name": "p", "version": market}]}))
        (self.root / "CHANGELOG.md").write_text(changelog)

    def run_lint(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = lint_release.main([str(self.root)])
        return code, out.getvalue()

    def test_matching_versions(self):
        code, out = self.run_lint()
        self.assertEqual(code, 0, out)

    def test_each_mismatch_fails_and_shows_all_three(self):
        for changes in ({"plugin": "0.3.0"}, {"market": "0.3.0"},
                        {"plugin": "0.3.0", "market": "0.3.0"}):
            with self.subTest(changes=changes):
                self.write(**changes)
                code, out = self.run_lint()
                self.assertEqual(code, 1, out)
                for name in ("plugin.json", "marketplace.json", "CHANGELOG.md", "0.3.1"):
                    self.assertIn(name, out)

    def test_a_version_heading_it_cannot_parse_is_not_skipped(self):
        for heading in ("## [0.4.0-rc1] - 2026-12-30", "## 0.4.0", "## v0.4.0 - 2026-12-30",
                        "## Version 0.4.0", "## [0.4]", "##[0.4.0]"):
            with self.subTest(heading=heading):
                self.write(changelog=CHANGELOG.replace("## [0.3.1]", heading + "\n\n## [0.3.1]"))
                code, out = self.run_lint()
                self.assertEqual(code, 1, out)
                self.assertIn("CHANGELOG.md", out)

    def test_other_headings_are_not_versions(self):
        self.write(changelog="## Review schedule\n\n" + CHANGELOG)
        code, out = self.run_lint()
        self.assertEqual(code, 0, out)

    def test_missing_or_broken_files(self):
        for name, text in ((".claude-plugin/plugin.json", "{"),
                           (".claude-plugin/plugin.json", "[]"),
                           (".claude-plugin/marketplace.json", '{"plugins": []}'),
                           ("CHANGELOG.md", "# Changelog\n\n## [Unreleased]\n"),
                           ("CHANGELOG.md", None)):
            with self.subTest(name=name, text=text):
                self.write()
                if text is None:
                    (self.root / name).unlink()
                else:
                    (self.root / name).write_text(text)
                code, out = self.run_lint()
                self.assertEqual(code, 1, out)
                self.assertIn(Path(name).name, out)


if __name__ == "__main__":
    unittest.main()
