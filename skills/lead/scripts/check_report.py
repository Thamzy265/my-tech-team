#!/usr/bin/env python3
"""Check a my-tech-team role report before the lead counts a gate as passed.

The report is untrusted input. It reaches git only as a hex commit id.

Usage: check_report.py [file|-] [--repo DIR --head REF] [--ignore PREFIX]...
Exit 0: valid and result is pass. 1: valid but not a pass, or stale.
Exit 2: missing or invalid report, or the commit could not be checked.
"""
import argparse
import json
import os
import re
import subprocess
import sys

MAX_BYTES = 1024 * 1024
ROLES = ("developer", "tester", "reviewer", "qa", "marketer")
NULL_COMMIT_ROLES = ("marketer", "tester", "qa")  # marketing, design read, scenario job
RESULTS = ("pass", "fail", "blocked")
SEVERITIES = ("critical", "high", "medium", "low")
STATUSES = ("open", "fixed", "accepted", "task", "no_change_needed")
BLOCKING = ("critical", "high", "medium")
KEYS = ("report", "role", "item", "branch", "commit", "result",
        "findings", "evidence", "blockers", "questions")
ALLOWED_PREFIXES = ("docs/", "tests/", "test/", "e2e/")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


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


def fenced_blocks(text):
    """Yield (language, body, closed) for every top-level fenced block."""
    fence, language, body = None, "", []
    for line in text.split("\n"):
        line = line.rstrip("\r")
        match = FENCE.match(line)
        if fence is None:
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = match.group(1)
                words = match.group(2).split()
                language = words[0].lower() if words else ""
                body = []
        elif (match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence)
              and not match.group(2).strip()):
            yield language, "\n".join(body), True
            fence = None
        else:
            body.append(line)
    if fence is not None:
        yield language, "\n".join(body), False


def find_report(text):
    if text.lstrip().startswith("{"):
        try:
            return load(text)
        except ValueError as exc:
            raise Invalid("not valid JSON: " + show(str(exc)))
    reports, problems = [], []
    for language, body, closed in fenced_blocks(text):
        if language != "json":
            continue
        try:
            data = load(body)
        except ValueError as exc:
            if '"report"' in body:
                problems.append("report block is not valid JSON: " + show(str(exc)))
            continue
        if isinstance(data, dict) and "report" in data:
            if closed:
                reports.append(data)
            else:
                problems.append("report block is not closed")
    if len(reports) + len(problems) > 1:
        raise Invalid("more than one report block")
    if problems:
        raise Invalid(*problems)
    if not reports:
        raise Invalid("no report block found")
    return reports[0]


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
    if not problems and data["result"] == "pass":
        for item in data["findings"]:
            if item["status"] == "open" and item["severity"] in BLOCKING:
                problems.append("result: pass with an open %s finding %s"
                                % (item["severity"], show(item["id"])))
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


def stale_reasons(commit, repo, head, ignore):
    """Why the gate at `commit` no longer covers `head`; empty when it does."""
    if git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise Invalid("not a git repository: " + show(repo))
    head_sha = None if head.startswith("-") else resolve(repo, head)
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
    diff = git(repo, "diff-tree", "-r", "-z", "--no-renames", "--name-only", sha, head_sha)
    if diff.returncode != 0:
        raise Invalid("git could not list the files changed since " + commit)
    prefixes = ALLOWED_PREFIXES + tuple(ignore)
    names = [n.decode("utf-8", "surrogateescape") for n in diff.stdout.split(b"\0") if n]
    changed = [n for n in names if not n.startswith(prefixes)]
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


def run(args):
    data = find_report(read(args.file))
    validate(data)
    reasons = []
    if data["result"] != "pass":
        reasons.append("not passed: result is " + data["result"])
    if args.repo is not None:
        reasons += stale_reasons(data["commit"], args.repo, args.head, args.ignore)
    if reasons:
        print("\n".join(reasons))
        return 1
    print("pass: %s %s" % (data["role"], data["commit"] or "(no commit)"))
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description="Check a my-tech-team role report.")
    parser.add_argument("file", nargs="?", default="-", help="report file, or - for stdin")
    parser.add_argument("--repo", help="repository to check the commit in")
    parser.add_argument("--head", help="ref the gate must still cover")
    parser.add_argument("--ignore", action="append", default=[], metavar="PREFIX",
                        help="path prefix whose changes do not make a gate stale")
    args = parser.parse_args(argv)
    if (args.repo is None) != (args.head is None):
        parser.error("--repo and --head go together")
    if "" in args.ignore:
        parser.error("--ignore needs a non-empty prefix")
    try:
        return run(args)
    except Invalid as exc:
        print("\n".join(exc.problems))
    except Exception as exc:  # never exit 1 (not passed) or 0 because the checker broke
        print("check_report failed: " + show(type(exc).__name__))
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
