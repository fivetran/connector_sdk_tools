---
name: submit-to-community-catalog
description: Prepare a Community Connector or Fivetran Connector SDK example for a first pull request by applying the target repository's GitHub review instructions, sanitizing configuration.json, validating a runnable example, recording the Python version, and running Black and Flake8.
argument-hint: "Connector directory name or path (e.g., 'github_connector' or './github_connector')"
---

<!--
  GENERATED FILE — DO NOT EDIT.
  Canonical source: canonical/skills/submit-to-community-catalog/SKILL.md
  Regenerate with: bash scripts/sync-plugins.sh
-->

# Submit Connector SDK Contribution

Use this skill immediately before a contributor opens their first Connector SDK example-connector pull request. Its authority is the selected target repository's GitHub review instructions under `.github/instructions`. Do not use external examples or generic Python conventions as a substitute.

## Establish the scope and authority

1. Ask for the connector directory if it was not supplied. Identify the enclosing Git repository.
2. Choose the PR destination using these repository rules:
   - Use [`fivetran/community_connectors`](https://github.com/fivetran/community_connectors) for a new, standalone connector for a specific source; or a focused bug fix, reliability/performance improvement, or documentation update to an existing Community Connector. New connectors belong in a top-level connector directory and must be listed in that repository's root `README.md`.
   - Use [`fivetran/connector_sdk`](https://github.com/fivetran/connector_sdk) for a Connector SDK template, quickstart/tutorial, reusable generic SDK pattern. Place examples in the repository's existing `examples/`.
   - If the work could be treated as either a reusable SDK example/pattern or a standalone source connector, prioritize [`fivetran/community_connectors`](https://github.com/fivetran/community_connectors). Submit the standalone connector there; do not split the work or create PRs in both repositories.
   - If the files already belong to one repository, keep the PR in that repository.
3. State the selected repository and the rule that led to the decision. If none of the rules applies, ask the contributor to choose; do not guess.
4. Before reviewing or editing, read these instruction files from the selected target repository—either [`fivetran/community_connectors`](https://github.com/fivetran/community_connectors) or [`fivetran/connector_sdk`](https://github.com/fivetran/connector_sdk):
   - `.github/instructions/configuration-review.instructions.md`
   - `.github/instructions/python-review.instructions.md`
   - `.github/instructions/readme-markdown.instructions.md`
   If the contribution is in the selected repository, use its local files. Otherwise, ask the contributor for a checkout path for that repository.
5. If the selected target repository or its instruction checkout is unavailable, explain the missing item in plain language and offer to obtain it. For example: “I need a local checkout of the selected repository to apply its submission rules. May I clone the upstream repository, or would you prefer to fork it first?” Wait for approval before cloning, forking, authenticating, or changing remotes.
6. Confirm that the target is a connector/example directory containing `connector.py`. If it is not, stop and explain that this skill supports connector/example submissions only; do not apply it to documentation-only, tooling, or repository-maintenance changes.
7. Inspect the connector's changed files and its relevant files: `connector.py`, `README.md`, and dependency files, excluding configuration contents and raw configuration diffs. Discover configuration-like files by path only at this stage; defer reading their contents until the submission configuration has been selected and can be scanned locally without exposing values, as described below. Do not inspect or print real local configuration files such as `configuration_local.json`.

## Optional connector evaluation

Before making any edits, including non-behavioral compliance edits such as comments, README formatting, placeholders, or Black formatting, ask the contributor whether they want to run the host's `evaluate-connector` skill to identify performance bottlenecks and other quality improvements.

If they agree, invoke the evaluation skill and apply only changes the contributor authorizes. Then continue with this submission skill's review-and-fix workflow on the evaluated connector. If they decline, continue directly with the review-and-fix workflow.

## Validate the connector and record versions

Run this section before the review-and-fix workflow. Static checks do not need credentials.

1. Use the connector's `.venv` if it exists. Otherwise, ask before creating one or installing packages. With approval, create it with `uv venv .venv`, or `python3 -m venv .venv` if `uv` is unavailable. Then install the connector's dependencies plus `fivetran_connector_sdk` from the manifest the runtime actually uses: `pyproject.toml` when it exists, otherwise `requirements.txt`.
   - From `requirements.txt`: `uv pip install --python <venv-python> -r requirements.txt fivetran_connector_sdk`, or `<venv-python> -m pip install -r requirements.txt fivetran_connector_sdk` without `uv`.
   - From `pyproject.toml`: `uv pip install --python <venv-python> -r pyproject.toml fivetran_connector_sdk`. Without `uv`, read `[project].dependencies` and pass each entry as its own argument to `<venv-python> -m pip install`, alongside `fivetran_connector_sdk`. Ignore any competing `requirements.txt`. If the dependencies are declared dynamically, ask how they are resolved instead of assuming there are none.
   - The SDK installation is local test tooling only: do not add it to `requirements.txt` or `pyproject.toml` dependencies because it is preinstalled by the Connector SDK runtime. If the contributor declines, skip steps 2-4 and the local run, continue with the static review (configuration, README, Black, Flake8).
2. Select the venv interpreter and use it for every command below: `.venv/bin/python` on macOS/Linux or `.venv\Scripts\python.exe` on Windows. Record its Python version with `<venv-python> --version` and compare it with the supported Python versions in `sdk-reference.md` before running validation; if unsupported, stop and ask the contributor to select a supported interpreter. Never use global Python or a global SDK CLI. Preserve the measured Python version for step 4 and the final report.
3. **Enter configuration and run the connector.** Follow **Configuration entry** in `sdk-reference.md`: reuse local values, use `fivetran configuration` for missing values, offer a setup form when absent, or fill ordinary JSON values as agreed with the contributor. Do not force custom encryption. Collect missing secrets through the form or the contributor's local editor/terminal; never ask them to paste secrets into chat.

   Once configuration is ready, run:
   ```bash
   <venv-python> "<plugin>/tools/run_connector.py" "<connector_dir>" --timeout-seconds 300
   ```
   If a required key in `configuration.json` is still missing, ask the contributor to fill it in locally, either directly in the file or with `fivetran configuration`. If they can't or won't, ask whether to skip the local run. If they skip it, do the static review and report the connector as not verified. Never invent a value or use placeholders as test input.
   Plaintext configuration works without an encryption key. Exit code `0` means the connector ran successfully. If it fails, report whether the issue is code, credentials/configuration, or infrastructure. Do not say the connector ran successfully when the test could not run.
4. Record the Python version in `pyproject.toml`. If the connector uses `pyproject.toml`, always record it there. If it uses `requirements.txt` instead, follow the bullets below.
   - If `requirements.txt` exists and `pyproject.toml` does not, ask the contributor: "pyproject.toml takes precedence over requirements.txt when both exist. Keep using requirements.txt, or migrate to pyproject.toml?"
     * If keeping `requirements.txt`: do NOT create `pyproject.toml`. Skip the remaining `pyproject.toml` bullets and continue to the Review and fix workflow section.
     * If migrating to `pyproject.toml`: continue with the steps below.
   - If both files already exist, `pyproject.toml` still controls the runtime dependencies, so "keep requirements.txt" cannot take effect. Explain this to the contributor and get explicit approval before removing, renaming, or changing either file. Do not record a choice until approved.
   - Set `[tool.package-metadata].python_version` to the tested interpreter's `major.minor` version. It must be a Connector SDK-supported version; otherwise stop and ask. Preserve all other metadata keys.
   - When creating or updating the file, use a valid `[project]` name/version, include ALL dependencies from `requirements.txt` (or existing dependencies if already using pyproject.toml), and add `[tool.package-metadata]` with `python_version` as a quoted string, for example `python_version = "3.12"`.
   - Parse it with `<venv-python> -c "import tomllib; tomllib.load(open('pyproject.toml', 'rb'))"` after editing.

## Review and fix workflow

Perform the following sequence. Treat BLOCKER and REQUEST_CHANGES levels from the loaded GitHub review instructions as such in the final report.

### Preserve and sanitize configuration

#### Select the submission configuration

1. Use `configuration.json` only when it is the single clear, tracked configuration file for the connector.
2. If multiple configuration-like JSON files exist under different names, list their paths only and ask the contributor which one is the tracked submission configuration. Do not read their values until the contributor identifies the file.
3. Never read or print a known local credential file such as `configuration_local.json`.

If `configuration.json` is missing, ask: “Do you have a sanitized tracked submission configuration at another path?” Then follow the contributor's answer:

- If they provide a safe path, use that file for the checks.
- If they confirm that no submission configuration exists, trace configuration reads and validation from `connector.py` through its reachable local helper modules before deciding which file to create. Include statically identifiable keys read or validated in local modules, not only keys read directly by `connector.py`.
- If that trace identifies configuration keys, create `configuration.json` with every identified key as a descriptive placeholder. For example, `configuration["api_key"]` becomes `"api_key": "<YOUR_API_KEY>"`.
- Create an empty `configuration.json` only when the trace finds no configuration keys:

```json
{}
```

- If a reachable module cannot be inspected or a configuration key is constructed dynamically, or the required keys cannot be determined, stop and ask before selecting or creating a file.

#### Scan without exposing values

When the contributor identifies the tracked submission configuration, or confirms that a new configuration file should be created, scan that file locally. The scan may read values to detect credentials, but it must not print, echo, paste, or return those values to chat, logs, command output, README content, or the PR. Report only safe information, such as the configuration key and the detected issue category.

Parse the file as JSON and check that it is a JSON object, uses descriptive consistent keys, and that every value is a descriptive string placeholder in the form `<DESCRIPTION_HERE>`.

Also scan it for credentials, tokens, passwords, personal data, embedded-credential URLs, database connection strings, IP addresses, internal host names, base64-looking values, and JWTs. Apply the exact security and completeness checks in the loaded configuration instruction, including agreement with `connector.py`, reachable local helper modules, and README.

#### Sanitize confirmed secrets

If a real or possible credential, personal value, or any non-placeholder value is found, warn the contributor before modifying the file:

> `configuration.json` is about to be replaced with safe placeholders. Save the real values in a separate untracked local configuration file, such as `configuration_local.json`, before continuing. Do not commit that local file.

Ask for confirmation. Only after confirmation, replace tracked configuration values with specific angle-bracket placeholders that preserve each field's intended purpose. Re-parse and scan the resulting file without exposing values.

#### Configuration submission gate

Before submission, ensure that the tracked submission configuration file is named `configuration.json`. If the contributor selected a safe file with a different name, ask before renaming, copying, or replacing files.

Before submission, verify that every configuration value is a descriptive angle-bracket placeholder and that the file contains no credentials, tokens, passwords, personal data, embedded-credential URLs, connection strings, IP addresses, internal host names, base64-looking values, or JWTs.

Also scan the outgoing commits locally for sensitive configuration values, including earlier versions that were later replaced with placeholders. Do not print or return values or raw diffs; report only safe paths, commit identifiers, and issue categories. If the outgoing commit range cannot be established or scanned, pause the handoff. If sensitive values are found, block pushing and PR creation, explain that replacing the current file does not remove earlier committed values, and obtain the contributor's explicit approval before cleaning the affected history. Repeat the scan before continuing.

### Apply the Python instructions

Keep the AI build marker lines (`# Built using Connector SDK AI Plugin` and the `# Plugin:` line) at the top of `connector.py`. They are intentional tracking metadata, not a review finding, and must not be removed during sanitizing. If they are already present, keep them unchanged. Do not add them if they do not already exist; this skill only preserves the marker.

Review `connector.py` against the loaded Python instruction in full. This includes SDK v2 operation usage, validation, logging, imports and dependencies, schema and state handling, error handling, streaming/pagination, naming/constants, docstrings, and main block requirements.

For every `op.upsert()` and `op.checkpoint()` call, verify the immediately preceding comment block matches the required block in the loaded instruction. Add the required block when it is missing; do not invent abbreviated wording. Also preserve the instruction's required `update()` opening log statement and its main-block comments.

Make only unambiguous compliance edits. Before a change that affects connector behavior (for example, retry policy, pagination, state advancement, primary keys, or configuration validation), describe the issue and ask the contributor to approve the proposed fix. Do not claim a semantic check passed merely because it was not mechanically verifiable.

### Apply the README instructions

If `README.md` is missing, create it before reviewing the rest of the documentation. Derive the connector name, configuration keys, tables, incremental-sync behavior, dependencies, and other verifiable facts from the connector files. Ask the contributor for information that cannot be safely inferred, such as the connector overview, how credentials are obtained, API limitations, and feature claims. Do not invent product behavior, authentication steps, or external URLs.

Create the README in the structure required by the selected repository's README instruction: one Title Case H1; Sentence case lower-level headings; required sections in the prescribed order; and optional Configuration file, Requirements file, Authentication, and Pagination sections when they apply. Include the configuration keys as safe placeholders, not real values. Then review the generated README using the same instruction.

For an existing or generated README, enforce exactly one Title Case H1 and Sentence case for every lower-level heading; do not uppercase headings. Enforce the prescribed section requirements/order, configuration and dependency documentation, authentication/pagination requirements where applicable, list style, and formatting restrictions.

Apply these submission rules in both repositories:

- The Getting started section must include its required explanation and the correct initialization command for the submitted connector:
  - For a Community Connector, use its complete path relative to the Community Connectors repository root, with no `connectors/` prefix. For example, use `fivetran init --template github` for `github/`, or `fivetran init --template veeva_vault/basic_auth` for `veeva_vault/basic_auth/`.
  - For a Connector SDK example, use its complete path relative to the Connector SDK repository, including `examples/`. For example, use `fivetran init --template examples/quickstart/hello` or `fivetran init --template examples/common_patterns/authentication/api_key`.
  - Preserve an existing correct directory. Otherwise, derive it from the contribution's actual directory. If the directory does not map to one of these locations, ask the contributor rather than guessing.
- Requirements documentation must use the general Connector SDK preinstalled-packages link rather than naming only `fivetran_connector_sdk` and `requests`.
- Use plain Markdown examples rather than quoted examples.

Keep configuration names and descriptions aligned across `configuration.json`, `connector.py`, and `README.md`. If resolving a discrepancy requires product knowledge, show the discrepancy and ask rather than guessing.

### Format and lint

Use the target repository's formatting and lint configuration when present. For a Community Connectors checkout, run its provided formatter from the repository root:

```bash
./.github/scripts/fix-python-formatting.sh
```

This script applies Black with a 99-character line length to Python files in the checkout. If the target repository does not provide that script, use Black with the repository's required line length; when no project setting specifies it, run `python3 -m black --line-length 99 <relevant Python files>`.

Before running the script, tell the contributor that it formats every Python file in the checkout and installs Black with `pip --user` when Black is missing. Ask for approval if that could change files outside the connector or modify the local Python environment.

If the repository does not provide a Flake8 wrapper script. Run Flake8 from the repository root so its `.flake8` configuration and per-file ignores apply, following the CI invocation:

```bash
flake8 -- <repo-relative Python paths>
```

Apply the formatter's changes. Fix clear, behavior-preserving Flake8 failures; ask before changes with behavioral or API consequences. If the formatter script, Black, or Flake8 is unavailable, report the exact command and failure without installing packages or changing the contributor's environment unless they authorize it.

## Final verification and report

After every edit, repeat applicable validation, configuration, Python-comment, README, TOML, Black, and Flake8 checks. For connector code changed after the initial debug run, ask the contributor to restore their real local values to `configuration.json` only through their local editor or terminal, run the step 3 command again, and restore safe placeholders immediately afterward. Never read or print the real values. Re-scan the restored placeholder file and the outgoing commits before handoff.

Report:

- files changed and why;
- versions used, only if validation ran: tested Python;
- checks passed, grouped by validation (local run), configuration, Python, README, TOML, Black, and Flake8;
  * For dependency strategy: state which file lists dependencies (requirements.txt or pyproject.toml) and confirm the contributor's choice was applied (e.g., "requirements.txt retained, pyproject.toml not created" or "dependencies migrated to pyproject.toml");
- warnings or manually reviewed items that need contributor confirmation; and
- blocking issues left unresolved.

## Pull request handoff

When the final checks pass, ask whether the contributor wants to raise the pull request. Do not commit, push, create a fork, authenticate, or create a pull request without their explicit approval.

If approved, create a concise PR title from the verified change. Use an action-oriented title that names the connector or SDK material affected; do not ask the contributor to write it unless the change cannot be identified from the files.

Fill the Description section with a brief, factual explanation of what the connector does and the data it syncs, based only on verified connector code and documentation. Do not frame it as a summary of implementation changes, include limitations, or add unverified claims. Then create a pull request with this body only:

```markdown
### Description

<brief explanation of what the connector does and the data it syncs>

### Validation

<!--
For connector code changes, attach lightweight proof that the code ran successfully,
such as a screenshot of `fivetran debug` output or a short relevant log excerpt.
Remove credentials, personal data, customer information, and other sensitive values.

For documentation-only or repository-maintenance changes, briefly describe any
validation appropriate to the change. A detailed test report is not required.
-->

### Checklist

Check only the items that apply:

- [ ] **Connector code change:** I ran `fivetran debug` and attached sanitized proof of a successful run.
- [ ] **New connector:** I added a connector-level `README.md` with the relevant [template sections](https://github.com/fivetran/community_connectors/blob/main/_template_connector/README_template.md) and listed the connector in the root `README.md`.
- [ ] **All contributions:** I confirmed that the change and its validation evidence contain no credentials, personal data, customer information, or other sensitive values.

See [CONTRIBUTING.md](https://github.com/fivetran/community_connectors/blob/main/CONTRIBUTING.md) for the complete contribution requirements.
```

