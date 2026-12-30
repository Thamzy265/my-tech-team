#!/usr/bin/env python3
"""Lint my-tech-team skills for rules the generic validators do not check."""
import json
import re
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_LINES = 500
MAX_DESCRIPTION = 1024
REQUIRED_HEADINGS = ["## Host safety"]
# Leftovers from the FlutterDeck originals. The skills must stay generic.
BANNED = [
    re.compile(r"\bdeck-(lead|developer|tester|reviewer|qa)\b", re.I),
    re.compile(r"flutterdeck", re.I),
    re.compile(r"\bpnpm\b", re.I),
    re.compile(r"\bzod\b", re.I),
]
# The lead has no report block: it reads the roles' blocks.
REPORT_ROLES = {"developer", "tester", "reviewer", "qa", "marketer"}
REPORT_KEYS = {"report", "role", "item", "branch", "commit", "result", "findings", "evidence", "blockers", "questions"}
REPORT_RESULTS = ("pass", "fail", "blocked")
SEVERITIES = ("critical", "high", "medium", "low")
STATUSES = ("open", "fixed", "accepted", "task", "no_change_needed")
COMMIT_RE = re.compile(r"[0-9a-f]{7,40}\Z")
JSON_FENCE_RE = re.compile(r"^```json\n(.*?)^```", re.M | re.S)
TEXT_SUFFIXES = {".md", ".html", ".py", ".sh", ".json", ".txt"}
BLOCK_SCALAR_RE = re.compile(r"^[>|][+-]?\d*$")
FILE_REF_RE = re.compile(r"(?<![\w/:.-])((?:references|assets|scripts)/[A-Za-z0-9._/-]+\.[a-z]+)")


def parse_frontmatter(text):
    """Return (top-level keys -> raw value, body). Only the YAML subset the skills use."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with '---' frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError("frontmatter is not closed with '---'")
    meta = {}
    for line in lines[1:end]:
        if not line.strip() or line.startswith((" ", "\t")):
            continue  # nested values (e.g. under metadata:)
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, "\n".join(lines[end + 1:])


def lint_report_block(role, body):
    """Check the example report block of a role skill (docs/design/v0.4.0.md, Report block)."""
    blocks = [b for b in JSON_FENCE_RE.findall(body) if '"report"' in b]
    if len(blocks) != 1:
        return [f"needs exactly one report block in a ```json fence (found {len(blocks)})"]
    try:
        report = json.loads(blocks[0])
    except ValueError as exc:
        return [f"report block: not valid JSON ({exc})"]
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        return [f"report block: keys must be exactly {', '.join(sorted(REPORT_KEYS))}"]

    errors = []

    def need(ok, message):
        if not ok:
            errors.append(f"report block: {message}")

    def items_have(field, keys):
        items = report[field]
        ok = isinstance(items, list) and all(isinstance(i, dict) and set(i) == keys for i in items)
        need(ok, f"{field} must be a list of objects with {', '.join(sorted(keys))}")
        return items if ok else []

    need(report["report"] == 1, "report must be 1")
    need(report["role"] == role, f"role must be '{role}'")
    need(report["result"] in REPORT_RESULTS, f"result must be one of {', '.join(REPORT_RESULTS)}")
    commit = report["commit"]
    need(COMMIT_RE.match(commit) if isinstance(commit, str) else commit is None and role == "marketer",
         "commit must be 7 to 40 hex characters (null only for the marketer's example)")
    evidence = report["evidence"]
    need(isinstance(evidence, list) and all(isinstance(e, str) for e in evidence),
         "evidence must be a list of strings")
    for field in ("blockers", "questions"):
        need(report[field], f"{field} must show a filled example, so that agents copy its keys")
    items_have("blockers", {"what", "who", "need", "impact"})
    for question in items_have("questions", {"question", "options", "recommendation"}):
        options = question["options"]
        need(isinstance(options, list) and 2 <= len(options) <= 4, "questions need 2 to 4 options")
    for finding in items_have("findings", {"id", "severity", "status", "summary"}):
        need(finding["severity"] in SEVERITIES and finding["status"] in STATUSES,
             f"findings need a severity ({', '.join(SEVERITIES)}) and a status ({', '.join(STATUSES)})")
        need(not (report["result"] == "pass" and finding["status"] == "open" and finding["severity"] != "low"),
             "pass is not allowed with an open critical, high or medium finding")
    return errors


def lint_skill(skill_dir):
    skill_dir = Path(skill_dir)
    path = skill_dir / "SKILL.md"
    errors = []
    text = path.read_text()
    try:
        meta, body = parse_frontmatter(text)
    except ValueError as exc:
        return [f"{path}: {exc}"]

    name = meta.get("name", "")
    if not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"{path}: invalid name '{name}'")
    if name != skill_dir.name:
        errors.append(f"{path}: name '{name}' does not match folder '{skill_dir.name}'")
    for key in sorted(set(meta) - ALLOWED_KEYS):
        errors.append(f"{path}: non-spec frontmatter key '{key}'")
    description = meta.get("description", "")
    if BLOCK_SCALAR_RE.match(description):
        errors.append(f"{path}: description must be a single line (block scalars '>' and '|' are not supported)")
    elif not 1 <= len(description) <= MAX_DESCRIPTION:
        errors.append(f"{path}: description must be 1-{MAX_DESCRIPTION} characters (got {len(description)})")
    line_count = len(text.splitlines())
    if line_count > MAX_LINES:
        errors.append(f"{path}: {line_count} lines; keep SKILL.md under {MAX_LINES}")
    for heading in REQUIRED_HEADINGS:
        if not any(line.strip() == heading for line in body.splitlines()):
            errors.append(f"{path}: missing '{heading}' section")
    if name in REPORT_ROLES:
        errors.extend(f"{path}: {e}" for e in lint_report_block(name, body))
    for ref in sorted(set(FILE_REF_RE.findall(body))):
        if not (skill_dir / ref).is_file():
            errors.append(f"{path}: missing file {ref}")
    for md in sorted(f for f in skill_dir.rglob("*") if f.is_file() and f.suffix in TEXT_SUFFIXES):
        content = md.read_text()
        for pattern in BANNED:
            m = pattern.search(content)
            if m:
                errors.append(f"{md}: project-specific term '{m.group(0)}'")
    return errors


def main(argv):
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent / "skills"
    errors = []
    for skill_md in sorted(root.glob("*/SKILL.md")):
        errors.extend(lint_skill(skill_md.parent))
    for e in errors:
        print(e)
    print(f"lint_skills: {len(list(root.glob('*/SKILL.md')))} skills, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
