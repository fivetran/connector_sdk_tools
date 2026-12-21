#!/usr/bin/env python3
"""Check the plugin version for a branch against its base.

Usage: python3 scripts/check_version.py [base-ref]   (default: origin/main)

Fails when:
  1. any file that carries the plugin version (see `sync-plugins.sh
     --list-version-files`) has a "version" that differs from version.json, or
  2. the branch changes shipped plugin files but version.json is not higher
     than on base-ref, or base-ref has no readable version.json.

Files are read as committed at HEAD, never from the working tree, so commit
the result of `--bump` before running this.

Users install the plugins straight from main, so every merge that changes
shipped files is a release: agents only pick up an update when the version
changes. Fix either failure with `bash scripts/sync-plugins.sh --bump`.
"""

import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[1]

# Paths that are not shipped to users, or that don't change what an agent does.
# A branch that only touches these needs no bump. Everything else (plugin
# trees, the root Gemini extension files, canonical sources) does.
NOT_SHIPPED = (
    "tests/*",
    "scripts/*",
    ".githooks/*",
    ".github/workflows/*",
    ".github/copilot-instructions.md",
    "CHANGELOG.md",
    "TODO.md",
    "LICENSE",
    ".gitignore",
    "version.json",
)

# Top-level and per-plugin READMEs (README.md, <plugin>/README.md) are docs only.
# Deeper READMEs, such as inside a skill, can be read by agents, so they count.
README_MAX_DEPTH = 2

FIX = "Run `bash scripts/sync-plugins.sh --bump` and commit the result."


class CheckError(Exception):
    """A problem that should be reported as a plain error, not a traceback."""


def git(*args):
    return subprocess.run(["git", *args], cwd=REPO_ROOT, check=True,
                          capture_output=True, text=True).stdout


def read_json_at_head(name):
    """Parse a JSON file as committed at HEAD.

    Reading the commit, not the working tree, means an uncommitted `--bump`
    can't make an unbumped commit look fine (the pre-push hook checks HEAD).
    """
    try:
        text = git("show", f"HEAD:{name}")
    except subprocess.CalledProcessError:
        raise CheckError(f"{name}: not found at HEAD (is it committed?)")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise CheckError(f"{name}: invalid JSON ({exc})")


# YYYY.M.D.N: UTC date without zero-padding, then a per-day counter from 1.
VERSION_RE = re.compile(r"(\d{4})\.([1-9]|1[0-2])\.([1-9]|[12]\d|3[01])\.([1-9]\d*)")


def parse_version(text):
    """The version as a comparable tuple, or None if it isn't YYYY.M.D.N."""
    match = VERSION_RE.fullmatch(text) if isinstance(text, str) else None
    return tuple(int(part) for part in match.groups()) if match else None


def versions_in(value):
    """Every "version" value anywhere in a JSON document, whatever its type."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "version":
                yield item
            else:
                yield from versions_in(item)
    elif isinstance(value, list):
        for item in value:
            yield from versions_in(item)


def version_files():
    out = subprocess.run(["bash", "scripts/sync-plugins.sh", "--list-version-files"],
                         cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line]


def check_consistent(expected):
    errors = []
    for name in version_files():
        try:
            document = read_json_at_head(name)
        except CheckError as exc:
            errors.append(f"{exc} (listed in sync-plugins.sh)" if "not found" in str(exc) else str(exc))
            continue
        found = list(versions_in(document))
        if not found:
            errors.append(f"{name}: no \"version\" field")
            continue
        # Every "version" must be this exact string: a null or number in one marketplace
        # entry must not hide behind a correct value elsewhere in the file.
        wrong = sorted({json.dumps(v) for v in found if v != expected})
        if wrong:
            errors.append(f"{name}: version {', '.join(wrong)}, expected \"{expected}\"")
    return errors


def is_shipped(path):
    parts = PurePosixPath(path).parts
    if parts[-1] == "README.md" and len(parts) <= README_MAX_DEPTH:
        return False
    return not any(fnmatch.fnmatch(path, pattern) for pattern in NOT_SHIPPED)


def check_bumped(base_ref, head_version):
    # --no-renames lists both sides of a move, so moving a shipped file into an
    # exempt folder still counts as removing a shipped file.
    changed = [p for p in git("diff", "--name-only", "--no-renames", f"{base_ref}...HEAD").splitlines() if p]
    shipped = [p for p in changed if is_shipped(p)]
    if not shipped:
        print(f"No shipped plugin files changed against {base_ref}; no bump needed.")
        return []
    # Fail closed: a base without a usable version means a wrong ref or a broken
    # checkout (e.g. a shallow clone), and skipping would let any PR through.
    try:
        base_version = json.loads(git("show", f"{base_ref}:version.json"))["version"]
    except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, TypeError):
        return [f"can't read a version from version.json on {base_ref}; "
                "check the base ref exists and was fetched (CI needs fetch-depth: 0)"]
    if parse_version(base_version) is None:
        return [f"{base_ref} has version {base_version!r}, which isn't YYYY.M.D.N"]
    if parse_version(head_version) > parse_version(base_version):
        print(f"Version bumped: {base_version} -> {head_version}.")
        return []
    listed = "\n".join(f"    {p}" for p in shipped[:10])
    more = f"\n    ... and {len(shipped) - 10} more" if len(shipped) > 10 else ""
    return [f"shipped plugin files changed but version.json ({head_version}) is not higher "
            f"than on {base_ref} ({base_version}):\n{listed}{more}"]


def main():
    base_ref = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    try:
        head_version = read_json_at_head("version.json").get("version")
    except (CheckError, AttributeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    if parse_version(head_version) is None:
        # Every later check compares against this, so stop here.
        print(f"ERROR: version.json has version {json.dumps(head_version)}, which isn't YYYY.M.D.N "
              "(UTC date without zero-padding, then a per-day counter from 1).", file=sys.stderr)
        print(FIX, file=sys.stderr)
        return 1
    try:
        errors = check_consistent(head_version) + check_bumped(base_ref, head_version)
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: `{' '.join(exc.cmd)}` failed: {(exc.stderr or '').strip()}", file=sys.stderr)
        return 1
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        print(FIX, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
