#!/usr/bin/env python3
"""Lint my-tech-team skills for rules the generic validators do not check."""
import json
import re
import sys
from pathlib import Path

# The report block format has one owner: the script that checks real reports.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "lead" / "scripts"))
import check_report  # noqa: E402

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
    """Check the example report block of a role skill (docs/design/v0.4.0.md, Report block).

    check_report.py decides what a valid report is. An example must also show every key."""
    blocks = [b for b in JSON_FENCE_RE.findall(body) if '"report"' in b]
    if len(blocks) != 1:
        return [f"needs exactly one report block in a ```json fence (found {len(blocks)})"]
    try:
        report = check_report.load(blocks[0])
    except ValueError as exc:
        return [f"report block: not valid JSON ({exc})"]
    keys = set(check_report.KEYS)
    checked = role in check_report.CHECKED_ROLES
    if checked:
        keys.add("checks")
    if not isinstance(report, dict) or set(report) != keys:
        return [f"report block: keys must be exactly {', '.join(sorted(keys))}"]

    errors = []
    try:
        check_report.validate(report)
    except check_report.Invalid as exc:
        errors = [f"report block: {problem}" for problem in exc.problems]

    def need(ok, message):
        if not ok:
            errors.append(f"report block: {message}")

    need(report["role"] == role, f"role must be '{role}'")
    if checked:
        wanted = {"what", *check_report.CHECK_COUNTS}
        need(isinstance(report["checks"], dict) and set(report["checks"]) == wanted,
             f"checks must show a filled example with {', '.join(sorted(wanted))}")
    need(report["commit"] is not None or role == "marketer",
         "commit must be 7 to 40 hex characters (null only for the marketer's example)")
    for field in ("blockers", "questions"):
        need(report[field], f"{field} must show a filled example, so that agents copy its keys")
    for field, wanted in (("findings", {"id", "severity", "status", "summary"}),
                          ("blockers", {"what", "who", "need", "impact"}),
                          ("questions", {"question", "options", "recommendation"})):
        items = report[field]
        need(isinstance(items, list) and all(isinstance(i, dict) and set(i) == wanted for i in items),
             f"{field} must be a list of objects with {', '.join(sorted(wanted))}")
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
