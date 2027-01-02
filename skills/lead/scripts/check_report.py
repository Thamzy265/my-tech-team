#!/usr/bin/env python3
"""Check a my-tech-team role report before the lead counts a gate as passed.

The report is untrusted input. It reaches git only as a hex commit id.

Usage: check_report.py [file|-] [--role ROLE] [--repo DIR --head REF] [--ignore PATH]...
Exit 0: valid and result is pass. 1: valid but not a pass, or stale.
Exit 2: missing or invalid report, or the commit could not be checked.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

MAX_BYTES = 1024 * 1024
ROLES = ("developer", "tester", "reviewer", "qa", "marketer")
NULL_COMMIT_ROLES = ("marketer", "tester", "qa")  # marketing, design read, scenario job or claim check
CHECKED_ROLES = ("tester", "qa")  # a pass on a commit needs `checks`: what ran
CHECK_COUNTS = ("passed", "failed", "not_run")
RESULTS = ("pass", "fail", "blocked")
SEVERITIES = ("critical", "high", "medium", "low")
STATUSES = ("open", "fixed", "accepted", "task", "no_change_needed")
BLOCKING = ("critical", "high", "medium")
# A pass with a critical, high or medium finding in one of these needs the lead's eye.
CONFIRM = {
    "accepted": "accepted %s finding %s needs the PM's dated decision in docs/status.md",
    "task": "%s finding %s marked task needs a dated line in the project's plan",
    "no_change_needed": "%s finding %s marked no_change_needed: check the reason given",
}
KEYS = ("report", "role", "item", "branch", "commit", "result",
        "findings", "evidence", "blockers", "questions")
# Changes to these don't make a gate stale: docs/ at the root, test folders and test files anywhere.
TEST_FOLDERS = ("tests", "test", "e2e", "__tests__", ".maestro")
TEST_NAMES = ("test_*.py", "playwright.config.*")
# x_test, x.test and x.spec are tests only as code: openapi.spec.yaml or load_test.sql ship.
TEST_SUFFIXES = ("_test", ".test", ".spec")
CODE_EXTENSIONS = ("py", "js", "jsx", "mjs", "cjs", "ts", "tsx", "mts", "cts", "vue", "svelte",
                   "go", "dart", "rb", "java", "kt", "swift", "rs", "php", "cs", "c", "cc",
                   "cpp", "ex", "exs", "sh")
FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")
REPORT_KEY = re.compile(r"""\breport["']?\s*:""")


class Invalid(Exception):
    """One or more problems, one line each."""

    def __init__(self, *problems):
        super().__init__(*problems)
        self.problems = problems


def show(value):
    """Quote anything from the report or the repository that isn't plain text."""
    text = value if isinstance(value, str) else repr(value)
    if not all(" " <= c <= "~" for c in text):
        text = json.dumps(text)
    return text if len(text) <= 200 else text[:200] + "..."


def unique_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("duplicate key " + show(key))
        data[key] = value
    return data


def load(text):
    try:
        return json.loads(text, object_pairs_hook=unique_keys)
    except RecursionError:
        raise ValueError("nested too deeply")


def scan(lines, indented, outside):
    """Yield (language, body, closed) for the fenced blocks in lines.

    A fence indented 4 or more spaces is an indented code block in Markdown, so
    those are a second pass over the lines outside the real blocks."""
    fence, language, body = None, "", []
    for line in lines:
        match = FENCE.match(line)
        deep = bool(match) and len(match.group(1).expandtabs(4)) > 3
        if fence is None:
            if (match and deep == indented
                    and not (match.group(2)[0] == "`" and "`" in match.group(3))):
                fence = match.group(2)
                words = match.group(3).split()
                language = words[0].lower() if words else ""
                body = []
            else:
                outside.append(line)
        elif (match and (indented or not deep) and match.group(2)[0] == fence[0]
              and len(match.group(2)) >= len(fence) and not match.group(3).strip()):
            yield language, "\n".join(body), True
            fence = None
        else:
            body.append(line)
    if fence is not None:
        yield language, "\n".join(body), False


def report_blocks(text):
    """Every block, in any fence, that is or tries to be a report: (data, problem)."""
    lines = [line.rstrip("\r") for line in text.split("\n")]
    outside = []
    for indented in (False, True):
        for language, body, closed in scan(lines if not indented else outside, indented,
                                           outside if not indented else []):
            data, problem = None, None
            try:
                data = load(body)
            except ValueError as exc:
                attempt = language.startswith("json") or body.lstrip().startswith("{")
                if not (attempt and REPORT_KEY.search(body)):
                    continue
                problem = "report block is not valid JSON: " + show(str(exc))
            else:
                if not (isinstance(data, dict) and "report" in data):
                    continue
                if not closed:
                    problem = "report block is not closed"
            if indented or language != "json":
                problem = "report block must be in a ```json fence indented at most 3 spaces"
            yield data, problem


def find_report(text):
    if text.lstrip().startswith("{"):
        try:
            return load(text)
        except ValueError as exc:
            raise Invalid("not valid JSON: " + show(str(exc)))
    found = list(report_blocks(text))
    if len(found) > 1:
        raise Invalid("more than one report block")
    if not found:
        raise Invalid("no report block found")
    data, problem = found[0]
    if problem:
        raise Invalid(problem)
    return data


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def check_finding(item):
    if not isinstance(item, dict):
        return "must be an object"
    if not is_text(item.get("id")) or not is_text(item.get("summary")):
        return "needs a text id and summary"
    if item.get("severity") not in SEVERITIES:
        return "severity must be one of " + ", ".join(SEVERITIES)
    if item.get("status") not in STATUSES:
        return "status must be one of " + ", ".join(STATUSES)
    return None


def check_blocker(item):
    fields = ("what", "who", "need", "impact")
    if not isinstance(item, dict) or not all(is_text(item.get(f)) for f in fields):
        return "needs text " + ", ".join(fields)
    return None


def check_question(item):
    if not isinstance(item, dict):
        return "must be an object"
    options = item.get("options")
    if not isinstance(options, list) or not 2 <= len(options) <= 4 or not all(map(is_text, options)):
        return "needs 2 to 4 text options"
    if not is_text(item.get("question")) or not is_text(item.get("recommendation")):
        return "needs a text question and recommendation"
    return None


def check_evidence(item):
    return None if is_text(item) else "must be text"


def check_checks(item):
    # type, not isinstance: true is an int to Python, and 1.0 is not a whole number.
    if (not isinstance(item, dict) or not is_text(item.get("what"))
            or not all(type(item.get(k)) is int and item[k] >= 0 for k in CHECK_COUNTS)):
        return "needs a text what and whole numbers, 0 or more, for " + ", ".join(CHECK_COUNTS)
    return None


LISTS = (("findings", check_finding), ("evidence", check_evidence),
         ("blockers", check_blocker), ("questions", check_question))


def validate(data):
    if not isinstance(data, dict):
        raise Invalid("report must be a JSON object")
    problems = [key + ": missing" for key in KEYS if key not in data]

    def bad(key, message):
        if key in data:
            problems.append(key + ": " + message)

    if type(data.get("report")) is not int or data.get("report") != 1:
        bad("report", "must be 1")
    if data.get("role") not in ROLES:
        bad("role", "must be one of " + ", ".join(ROLES))
    for key in ("item", "branch"):
        if not is_text(data.get(key)):
            bad(key, "must be non-empty text")
    commit = data.get("commit")
    if commit is None:
        if data.get("role") in ("developer", "reviewer"):
            bad("commit", "required for a developer or reviewer report")
    elif not (isinstance(commit, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", commit)):
        bad("commit", "must be 7 to 40 hex characters or null, got " + show(commit))
    if data.get("result") not in RESULTS:
        bad("result", "must be one of " + ", ".join(RESULTS) + ", got " + show(data.get("result")))
    for key, check in LISTS:
        items = data.get(key)
        if not isinstance(items, list):
            bad(key, "must be a list")
            continue
        for index, item in enumerate(items):
            message = check(item)
            if message:
                problems.append("%s[%d]: %s" % (key, index, message))
    checks = data.get("checks")
    if checks is not None and check_checks(checks):
        problems.append("checks: " + check_checks(checks))
    if not problems and data["result"] == "pass":
        if checks is not None and checks["failed"]:
            problems.append("checks: a pass is not allowed with a failed check; report fail")
        elif (data["role"] in CHECKED_ROLES and data["commit"] is not None
              and (checks is None or not checks["passed"])):
            problems.append("checks: a %s pass on a commit needs at least 1 passed check; "
                            "if nothing ran, report blocked" % data["role"])
        for item in data["findings"]:
            severity, status = item["severity"], item["status"]
            if status == "open" and severity in BLOCKING:
                problems.append("pass is not allowed with an open %s finding %s"
                                % (severity, show(item["id"])))
            elif status == "task" and severity in ("critical", "high"):
                problems.append("pass is not allowed with %s finding %s marked task: "
                                "only medium or low can be deferred" % (severity, show(item["id"])))
    if problems:
        raise Invalid(*problems)


def git(repo, *args):
    env = dict(os.environ, GIT_NO_REPLACE_OBJECTS="1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY"):
        env.pop(name, None)
    try:
        return subprocess.run(["git", "-C", repo] + list(args), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Invalid("git failed: " + show(str(exc)))


def resolve(repo, ref):
    proc = git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", ref + "^{commit}")
    return proc.stdout.decode().strip() if proc.returncode == 0 else None


def resolve_head(repo, head):
    """A branch wins over a tag of the same name; a commit id or HEAD still works."""
    if head.startswith("-"):
        return None
    return resolve(repo, "refs/heads/" + head) or resolve(repo, head)


def is_test_file(base):
    stem, _, extension = base.rpartition(".")
    return (any(fnmatch.fnmatchcase(base, pattern) for pattern in TEST_NAMES)
            or (extension in CODE_EXTENSIONS and stem.endswith(TEST_SUFFIXES)))


def exempt(name, ignore):
    """True if a change to this repository path leaves a gate valid."""
    parts = name.split("/")
    return ((len(parts) > 1 and parts[0] == "docs")
            or any(folder in TEST_FOLDERS for folder in parts[:-1])
            or is_test_file(parts[-1])
            or any(name == path or (path.endswith("/") and name.startswith(path))
                   for path in ignore))


def stale_reasons(commit, repo, head, ignore):
    """Why the gate at `commit` no longer covers `head`; empty when it does."""
    if git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Invalid("not a git repository: " + show(repo))
    head_sha = resolve_head(repo, head)
    if head_sha is None:
        raise Invalid("unknown head: " + show(head))
    if commit is None:
        return ["stale: the report has no commit, so it cannot pass a gate on code"]
    sha = resolve(repo, commit)
    # A branch or tag can be named like a commit id: only a real id counts.
    if sha is None or not sha.startswith(commit.lower()):
        raise Invalid("unknown commit: %s is not a commit in this repository" % commit)
    ancestor = git(repo, "merge-base", "--is-ancestor", sha, head_sha).returncode
    if ancestor == 1:
        return ["stale: commit %s is not an ancestor of %s" % (commit, show(head))]
    if ancestor != 0:
        raise Invalid("git could not compare %s with %s" % (commit, show(head)))
    # --ignore-submodules=none: .gitmodules or .git/config must not hide a submodule bump.
    diff = git(repo, "diff-tree", "-r", "-z", "--no-renames", "--name-only",
               "--ignore-submodules=none", sha, head_sha)
    if diff.returncode != 0:
        raise Invalid("git could not list the files changed since " + commit)
    names = [n.decode("utf-8", "surrogateescape") for n in diff.stdout.split(b"\0") if n]
    changed = [n for n in names if not exempt(n, ignore)]
    if not changed:
        return []
    return ["stale: changed since %s:" % commit] + ["  " + show(n) for n in changed]


def read(path):
    try:
        if path == "-":
            raw = sys.stdin.buffer.read(MAX_BYTES + 1)
        else:
            with open(path, "rb") as handle:
                raw = handle.read(MAX_BYTES + 1)
    except OSError as exc:
        raise Invalid("cannot read report: " + show(str(exc)))
    if len(raw) > MAX_BYTES:
        raise Invalid("report is too large (over %d bytes)" % MAX_BYTES)
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid("report is not UTF-8 text")


def notes(data):
    """What the lead must still look at in a report that says pass."""
    for item in data["findings"]:
        if item["severity"] in BLOCKING and item["status"] in CONFIRM:
            yield "confirm: " + CONFIRM[item["status"]] % (item["severity"], show(item["id"]))
    for item in data["blockers"]:
        yield ("blocker on a pass: %s (who: %s; need: %s)"
               % (show(item["what"]), show(item["who"]), show(item["need"])))


def run(args):
    data = find_report(read(args.file))
    validate(data)
    if args.role and data["role"] != args.role:
        raise Invalid("role: expected a %s report, got %s" % (args.role, data["role"]))
    if data["result"] != "pass":
        # No gate to tie to a commit, and the branch may not exist yet.
        print("not passed: result is " + data["result"])
        return 1
    for line in notes(data):
        print(line)
    if args.repo is not None:
        reasons = stale_reasons(data["commit"], args.repo, args.head, args.ignore)
        if reasons:
            print("\n".join(reasons))
            return 1
    print("pass: %s %s" % (data["role"], data["commit"] or "(no commit)"))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="Check a my-tech-team role report.")
    parser.add_argument("file", nargs="?", default="-", help="report file, or - for stdin")
    parser.add_argument("--role", choices=ROLES, help="the role the report must be from")
    parser.add_argument("--repo", help="repository to check the commit in")
    parser.add_argument("--head", help="ref the gate must still cover")
    parser.add_argument("--ignore", action="append", default=[], metavar="PATH",
                        help="a file, or a folder ending in /, whose changes do not make "
                             "a gate stale")
    args = parser.parse_args(argv)
    if (args.repo is None) != (args.head is None):
        parser.error("--repo and --head go together")
    if "" in args.ignore:
        parser.error("--ignore needs a path")
    try:
        return run(args)
    except Invalid as exc:
        print("\n".join(exc.problems))
    except Exception as exc:  # never exit 1 (not passed) or 0 because the checker broke
        print("check_report failed: " + show(type(exc).__name__))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
