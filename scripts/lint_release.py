#!/usr/bin/env python3
"""The release version is written in three places. Check they match."""
import json
import re
import sys
from pathlib import Path

PLUGIN = ".claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
HEADING = re.compile(r"## \[(\d+\.\d+\.\d+)\]")


def newest_entry(text):
    """Version of the first version heading; None if there is none or it can't be read."""
    for line in text.splitlines():
        if not re.match(r"##(?!#)", line):
            continue
        title = line[2:].strip()
        if title.lower().startswith("[unreleased]"):
            continue
        if title.startswith("[") or re.search(r"\d+\.\d+", title):
            # Never skip on to an older entry: that could hide a release.
            match = HEADING.match(line)
            return match.group(1) if match else None
    return None


def versions(root):
    """Return ({file: version}, [errors])."""
    found, errors = {}, []

    def read(name, get):
        try:
            version = get((root / name).read_text(encoding="utf-8"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
            version = None
        if isinstance(version, str):
            found[name] = version
        else:
            errors.append("%s: no version found" % name)

    def plugin_name():
        return json.loads((root / PLUGIN).read_text(encoding="utf-8"))["name"]

    read(PLUGIN, lambda text: json.loads(text)["version"])
    read(MARKETPLACE, lambda text: next(
        p for p in json.loads(text)["plugins"] if p["name"] == plugin_name())["version"])
    read("CHANGELOG.md", newest_entry)
    return found, errors


def main(argv):
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    found, errors = versions(root)
    if len(set(found.values())) > 1:
        errors.append("versions differ: " + ", ".join(
            "%s %s" % (name, version) for name, version in found.items()))
    for error in errors:
        print(error)
    print("lint_release: %d errors" % len(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
