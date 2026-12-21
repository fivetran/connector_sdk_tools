# Copilot instructions for connector_sdk_tools

<!--
  TEMPORARY: the version-bump section below stands in for the "Plugin version
  is bumped" CI check, which can't run while GitHub Actions is disabled for
  this repo. Remove that section once Actions is enabled and the check is a
  required status check on main.
-->

## Pull request review: plugin version bump

Users install these plugins straight from `main`, so every merge that changes shipped files is a release, and agents only pick up an update when the version changes.

When reviewing a pull request:

- If it changes any shipped plugin file and `version.json` is not higher than on `main`, flag it and tell the author to run `bash scripts/sync-plugins.sh --bump` and commit the result.
- Paths that are not shipped, and need no bump, are listed in `NOT_SHIPPED` in `scripts/check_version.py`: tests, scripts, git hooks, workflows, the root and per-plugin README files (a README deeper in a skill counts as shipped), `CHANGELOG.md`, `TODO.md`, `LICENSE`, `.gitignore`, and this file. A moved or deleted shipped file still counts as a shipped change.
- Every `"version"` field in the files listed by `bash scripts/sync-plugins.sh --list-version-files` must equal `version.json`. Flag any that differ.
