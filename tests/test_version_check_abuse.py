"""Odd versions, odd tags and odd machines for version_check.sh. No network."""
import os
import shutil
import subprocess
import unittest

import test_version_check as base


class Setup(unittest.TestCase):
    setUp = base.VersionCheckTest.setUp
    manifest = base.VersionCheckTest.manifest
    fake_git = base.VersionCheckTest.fake_git
    tags = base.VersionCheckTest.tags
    run_check = base.VersionCheckTest.run_check


class VersionAbuseTest(Setup):
    def test_two_digit_part_installed_against_one_digit_release(self):
        self.manifest(version="0.10.0")
        self.tags("v0.9.0")
        self.assertEqual(self.run_check(),
                         "version check: up to date (0.10.0 installed, newest release 0.9.0)")

    def test_odd_tags_are_not_releases(self):
        self.tags("v0.3.0", "v9.0.0-rc1", "v9.0", "v9.0.0.1", "9.0.0", "release/v9.0.0.x",
                  "v9.0.0;id", "v$(id)")
        self.assertEqual(self.run_check(), "version check: up to date (0.3.0)")

    def test_no_git(self):
        only = self.bin.parent / "only"
        only.mkdir()
        for tool in ("sh", "sed", "head", "sort", "tail", "mktemp", "rm", "dirname", "sleep"):
            (only / tool).symlink_to(shutil.which(tool))
        proc = subprocess.run([str(only / "sh"), str(self.script)], env={"PATH": str(only)},
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        self.assertEqual((proc.returncode, proc.stdout, proc.stderr),
                         (0, b"version check: skipped (git not found)\n", b""))

    def test_no_plugin_json(self):
        (self.root / ".claude-plugin" / "plugin.json").unlink()
        self.tags("v9.0.0")
        self.assertEqual(self.run_check(), "version check: skipped (not installed as a plugin)")

    # --- repros ---

    def test_release_is_newer_than_its_own_pre_release(self):
        """BUG: 0.4.0-rc1 installed is reported as up to date when 0.4.0 is out."""
        self.manifest(version="0.4.0-rc1")
        self.tags("v0.4.0")
        self.assertEqual(self.run_check(),
                         "version check: update available: 0.4.0-rc1 installed, 0.4.0 released")

    def test_inherited_git_dir_does_not_reach_git(self):
        """BUG: with GIT_DIR exported (inside a git hook), that repository's config applies."""
        self.fake_git('[ -z "$GIT_DIR" ] || exit 1\n'
                      "printf '%s\\trefs/tags/%s\\n' abc v0.3.0")
        old = os.environ.get("GIT_DIR")
        os.environ["GIT_DIR"] = str(self.root)
        try:
            self.assertEqual(self.run_check(), "version check: up to date (0.3.0)")
        finally:
            if old is None:
                del os.environ["GIT_DIR"]
            else:
                os.environ["GIT_DIR"] = old


del base

if __name__ == "__main__":
    unittest.main()
