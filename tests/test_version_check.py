import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "skills" / "lead" / "scripts" / "version_check.sh"
URL = "https://example.test/owner/my-tech-team"


class VersionCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "plugin"
        scripts = self.root / "skills" / "lead" / "scripts"
        scripts.mkdir(parents=True)
        shutil.copy(SCRIPT, scripts)
        self.script = scripts / SCRIPT.name
        self.bin = Path(tmp.name) / "bin"
        self.bin.mkdir()
        self.args = Path(tmp.name) / "args"
        self.manifest()

    def manifest(self, version="0.3.0", name="my-tech-team", repository=URL):
        (self.root / ".claude-plugin").mkdir(exist_ok=True)
        (self.root / ".claude-plugin" / "plugin.json").write_text(
            '{\n  "name": "%s",\n  "version": "%s",\n  "author": { "name": "x" },\n'
            '  "repository": "%s"\n}\n' % (name, version, repository))

    def fake_git(self, body):
        """The only git on PATH that the script can find first: no network."""
        path = self.bin / "git"
        path.write_text('#!/bin/sh\necho "$@" >> "%s"\n%s\n' % (self.args, body))
        path.chmod(0o755)

    def tags(self, *names):
        lines = "".join("printf '%%s\\trefs/tags/%%s\\n' abc '%s'\n" % n for n in names)
        self.fake_git(lines or ":")

    def run_check(self):
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"])
        proc = subprocess.run(["sh", str(self.script)], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        lines = proc.stdout.decode().splitlines()
        self.assertEqual(len(lines), 1, lines)
        return lines[0]

    def test_update_available_compares_numbers_not_text(self):
        self.tags("v0.3.0", "v0.10.0", "v0.10.0^{}", "v0.9.1", "v1.0.0-rc1", "nightly")
        self.assertEqual(self.run_check(),
                         "version check: update available: 0.3.0 installed, 0.10.0 released")

    def test_up_to_date(self):
        self.tags("v0.2.0", "v0.3.0")
        self.assertEqual(self.run_check(), "version check: up to date (0.3.0)")

    def test_newer_than_the_newest_release(self):
        self.manifest(version="0.4.0")
        self.tags("v0.3.0")
        self.assertEqual(self.run_check(),
                         "version check: up to date (0.4.0 installed, newest release 0.3.0)")

    def test_pre_release_and_build_versions(self):
        cases = {
            "0.4.0-rc1": "version check: up to date (0.4.0-rc1 installed, newest release 0.3.0)",
            "0.3.0+build.1": "version check: up to date (0.3.0+build.1)",
            "0.2.0-rc1": "version check: update available: 0.2.0-rc1 installed, 0.3.0 released",
        }
        self.tags("v0.3.0")
        for version, line in cases.items():
            with self.subTest(version=version):
                self.manifest(version=version)
                self.assertEqual(self.run_check(), line)

    def test_only_lists_tags_of_the_plugin_repository(self):
        self.tags("v0.3.0")
        self.run_check()
        args = self.args.read_text()
        self.assertIn("ls-remote --tags -- " + URL, args)
        self.assertIn("credential.helper=", args)

    def test_no_release_tags(self):
        self.tags()
        self.assertEqual(self.run_check(), "version check: skipped (no release tags)")

    def test_offline(self):
        self.fake_git("echo 'fatal: unable to access' >&2; exit 128")
        self.assertEqual(self.run_check(),
                         "version check: skipped (cannot reach the repository)")

    def test_gives_up_after_five_seconds(self):
        for body in ("exec sleep 30", "sleep 30"):
            with self.subTest(body=body):
                self.fake_git(body)
                start = time.monotonic()
                line = self.run_check()
                self.assertLess(time.monotonic() - start, 5.5)
                self.assertEqual(line, "version check: skipped (timed out)")

    def test_not_installed_as_a_plugin(self):
        self.tags("v9.0.0")
        shutil.rmtree(self.root / ".claude-plugin")
        self.assertEqual(self.run_check(), "version check: skipped (not installed as a plugin)")
        self.manifest(name="something-else")
        self.assertEqual(self.run_check(), "version check: skipped (not installed as a plugin)")
        self.assertFalse(self.args.exists())

    def test_refuses_a_repository_that_is_not_https(self):
        self.tags("v9.0.0")
        for url in ("ext::sh -c true", "--upload-pack=x", ""):
            with self.subTest(url=url):
                self.manifest(repository=url)
                self.assertEqual(self.run_check(),
                                 "version check: skipped (no https repository)")
        self.assertFalse(self.args.exists())


if __name__ == "__main__":
    unittest.main()
