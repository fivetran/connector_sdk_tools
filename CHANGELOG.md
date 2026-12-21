# Changelog

Changes for the Fivetran AI coding agent tools in this repository.

## December 2026

### fivetran-connector-sdk-tools 2026.12.17.1

- Telemetry events now include `actor_id`, the anonymous actor_id that the Fivetran Connector SDK CLI already creates in `~/.fivetran/connector_sdk/_config.json`. It is reused, never generated: when there is no such ID the field is `null`. It lets plugin usage be counted per installation rather than per event, and joined with CLI usage.
- The ID is not used when that config sets `is_telemetry_enabled` to `false`. Opting out of CLI telemetry is not consent to be correlated here. The plugin's own opt-out (`DO_NOT_TRACK` or `FIVETRAN_TELEMETRY_DISABLED`) is unchanged and still governs whether any event is sent.
- The one-time telemetry notice is shown again to users who saw the earlier one. It is keyed to a new marker file, `telemetry-notice-shown-v2`, because the events now carry an actor_id that the earlier notice did not describe. No event is sent on that run.
- No account or user identity is collected, no credentials are read, and no network call was added.

### fivetran-connector-sdk-tools 2026.12.3.2

- `submit-to-community-catalog` now runs the connector locally via `tools/run_connector.py` before submission and records the Python version used.

### fivetran-connector-sdk-tools 2026.12.3.1

- Telemetry now honors `DO_NOT_TRACK` in addition to `FIVETRAN_TELEMETRY_DISABLED`. Both accept `1` or `true`.
- Added a one-time telemetry notice, shown the first time a skill is used in each AI tool, that links to the Data Use and Telemetry docs page. No event is sent on that run. In Cursor the notice is shown by blocking that first prompt once; submit it again to run it.
- Claude Code: the hook now runs on `UserPromptExpansion` for this plugin's skill commands only, instead of on every prompt. Codex, Cursor, and Gemini keep a prompt hook that reads only the leading `/` or `$` token.
- The data sent is unchanged.

## November 2026

### fivetran-connector-sdk-tools 2026.11.24.1

- Added `feature-index.md`, a discovery index of recent Connector SDK features with one-line summaries, suggest-when guidance, docs links, and examples. Skills and workflows point to it so the agent suggests relevant features without relying on the agent reading the full reference.
- `sync-plugins.sh` copies `feature-index.md` to every plugin tree.

### fivetran-connector-sdk-tools 2026.11.18.3

- Documented the `fivetran package delete <package-id>` command in sdk-reference.md and deploy-connector.

### fivetran-connector-sdk-tools 2026.11.18.2

- Added Python 3.15 to the supported Python versions (now 3.11 to 3.15). The options file and package-level defaults no longer carry a Python version caveat, because the CLI requires Python 3.11 or later.

### fivetran-connector-sdk-tools 2026.11.18.1

- Renamed `connector-sdk-submit` to `submit-to-community-catalog` across plugin manifests, skills, commands, and documentation.

### fivetran-connector-sdk-tools 2026.11.17.1

- Documented the mixed schema behavior for multiple schema connectors to clearly explain the rejection and error handling when conflicting schemas are detected.
- Resolved an issue in Claude Code that caused duplicate list entries to appear when a skill and a command shared the exact same name.

### fivetran-connector-sdk-tools 2026.11.10.1

- Added a Cursor CLI plugin with the existing Connector SDK skills, specialized agents, workflows, SDK reference, and shared tools.
- Added repository-based Cursor marketplace packaging and synchronized Cursor output generation.

### fivetran-connector-sdk-tools 2026.11.9.1

- Documented the Connector SDK 3.0.0 stateless CLI: field resolution order (flag, environment variable, options file, SDK default), the options file and one-time automatic migration, and the `--python-version` (and Hybrid Deployment agent ID) now required on redeploy (new connections use the SDK and destination defaults), in sdk-reference.md and deploy-connector.
- Documented the `pyproject.toml` `[tool.package-metadata]` default for `python_version`, the first-deploy auto-selection of the migrated profile, and the server drift warning.
- Documented options-file profile behavior (no inheritance, failure cases), that migration always writes to `~/.fivetran/connector_sdk/options.toml`, that `--package-id` ignores `pyproject.toml` defaults, and that `naming` is new-connection only and not a `deploy_connector.py` flag.
- `deploy_connector.py` now accepts `--python` as an alias of `--python-version` and forwards `--python-version`, `--options-file`, `--profile`, `--proxy-id`, `--proxy-host-config-key` and `--hybrid-deployment-agent-id` to `fivetran deploy`; deploy-connector gained SDK 3.0.0 guidance and troubleshooting.

### fivetran-connector-sdk-tools 2026.11.5.1

- Documented Record-and-Replay Regression Testing (Public Preview) in sdk-reference.md: the `@action` decorator and `match`, `fivetran debug --record`/`--replay`/`--max-records`/`--yes`, the `fixtures/<scenario>/` layout, JSON-serializable data, error messages, and the limits (unrecorded reads, repeated identical calls, thread ordering, and sensitive data stored in fixtures).
- run_connector.py now accepts `--record <scenario>`, `--max-records`, `--replay <scenario>`, and `--yes` and forwards them to `fivetran debug`, so recording and replay keep decrypting configuration; invalid combinations and scenario names are rejected before the run, with tests.
- test-connector gained a record, replay, analyse differences, and iterate workflow; connector-fixer replays existing scenarios before and after a change and asks whether a difference is a regression or intended; connector-generator and build-connector add `@action` only on request; evaluate-connector checks `@action` usage and warns about sensitive data in `fixtures/`.

### fivetran-connector-sdk-tools 2026.11.4.1

- AI build marker for connectors built or migrated by the plugin: connectors now start with `# Built using Connector SDK AI Plugin`, followed by `# Plugin: fivetran-connector-sdk (<agent>) | Version: <version>`, so AI-built connectors can be tracked. The build, generator, and migrate instructions add it; the fixer and submit instructions keep it; and `scripts/sync-plugins.sh` fills in the agent and version for each generated plugin tree.

### fivetran-connector-sdk-tools 2026.11.3.1

- Documented regular and deferred truncate in sdk-reference.md: `op.truncate(table="t")` is applied at the next checkpoint, even if the sync fails later, and `op.truncate(table="t", deferred=True)` is applied only after `update()` returns successfully, so a failed sync deletes nothing. Covers when to use each, repeated calls, what happens after a failed sync, and that older SDK versions raise `TypeError` for `deferred`.
- connector-fixer lists `deferred` in its operations, fixes the `TypeError` an older SDK raises for it, and has a "Replacing a Table's Contents" revision pattern; test-connector reports soft-deleted rows when a connector truncates; connector-validator points full refreshes at `op.truncate`.
- connector-generator prefers `deferred=True` before a full-table reload; evaluate-connector flags a regular truncate followed by a reload of the same table as a good-to-have finding; the Meltano and Airbyte migrators ask for a regular-or-deferred decision on full-table and overwrite streams; the Functions migrator maps `softDelete` to a regular truncate.
- Connection creation via setup form (visible packages). Documented in sdk-reference.md and deploy-connector's SKILL.md that `[tool.package-metadata].visible = true` in `pyproject.toml` marks a package as visible so it appears in the Fivetran dashboard for users to create connections from via its setup form, and that a visible package **must** implement `configuration_form()`. Also documented the `[tool.package-metadata].proxy_host_config_key` field: it names the `configuration` key holding the Proxy Agent `host:port` endpoint(s) (which must be defined in `configuration_form()`), and when omitted the setup form falls back to the default `host`/`hosts` keys, so one of those must be defined in the form instead.

## October 2026

### fivetran-connector-sdk-tools 2026.10.27.1

- Added `connector-sdk-submit`, which checks a [Connector SDK](https://github.com/fivetran/connector_sdk) example or [Community Connector](https://github.com/fivetran/community_connectors) against repository submission rules, removes credentials from `configuration.json`, and prepares it for a pull request.

### fivetran-connector-sdk-tools 2026.10.19.1

- Multiple Schemas support in sdk-reference.md
- connector-generator uses it only on request or when the source clearly has several schemas; connector-fixer warns about the re-sync and covers common errors; evaluate-connector validates `schema` usage (non-empty string, `schema=` on operations for schema-qualified tables) and offers it as an optional suggestion; connector-validator asks about multiple source schemas.
- test-connector and build-connector now list tables from all warehouse.db schemas instead of only `tester`.

### fivetran-connector-sdk-tools 2026.10.14.1

- Documented 1:N Reusable Packages (Private Preview) in sdk-reference.md: `fivetran package create`/`update`/`list` and the hidden `fivetran deploy --package-id <id>` flag, including the shared-package guard that blocks a routine redeploy from silently detaching a connection from a shared package group, and the no-op when rebinding to the package a connection already uses.
- deploy_connector.py now accepts `--package-id` and forwards it to `fivetran deploy`, so an existing wrapper-based deploy can bind a new connection to, or rebind an existing connection onto, a reusable package instead of uploading local code (requiring either `--connection-id` or both `--destination` and `--connection`, and rejecting it alongside `--start-sync`, which only unpauses an existing connection and never deploys/rebinds a package); deploy-connector's SKILL.md gained a "Reusable Packages (1:N)" section covering `package create`/`update`/`list`, binding/rebinding via `--package-id`, the skipped `connector.py`/local validation, and the shared-package redeploy guard; and regression tests were added covering `--package-id` forwarding for both new and existing connections (including with no local `connector.py`), the flag being omitted when unsupplied, and each rejected invalid combination.

## September 2026

### fivetran-connector-sdk-tools 2026.9.17.2

- Put repair outcome verification in the fixer workflow rather than the deployment skill.
- Validate against evidence from after the change, pursue required validation through approval, and distinguish pending outcomes from failures.

### fivetran-connector-sdk-tools 2026.9.18.1

- Corrected runtime facts in sdk-reference.md against the current SDK source/CLI: production and local-debug memory limit is 4 GB (was documented as 1 GB in production), the default deploy Python version is 3.14 (was documented as 3.13), and dropped an unverified "0.5 vCPUs" claim not found in any current source.
- Broadened the `exit()` gotcha to also cover `sys.exit()` and `os._exit()` — the SDK's own static check in `connector.py` flags all three, not just bare `exit()`.
- Documented that the `Connector(...)` instance must be assigned to a module-level variable named exactly `connector` — the SDK looks for that name specifically; any other name is a SEVERE error even for an otherwise-valid object. Added as a required check in evaluate-connector.

- Documented the Connector SDK setup form (`configuration_form`, `ConfigurationForm`, `form_field.TextField|DropdownField|ToggleField`, `ConfigurationForm.add_test`/`Test`) in sdk-reference.md, closing an awareness gap inherited by every downstream skill and agent.
- connector-generator now offers to add a setup form when the connector needs credentials or dashboard-configurable settings, and only adds one with the user's agreement.
- evaluate-connector flags a missing `configuration_form()` as a good-to-have "Configurability" finding when `connector.py` reads credential- or connection-specific-looking keys from the `configuration` dict (never based on `configuration.json`'s actual contents, which the evaluator does not read).
- deploy-connector now warns that redeploying with a local `configuration.json` updates the connection's stored configuration (not just the code), so local-only values should be checked before a routine redeploy.
- build-connector now confirms the project/connector name with the user before scaffolding, instead of silently deriving it from the current path.
- test-connector adds guidance for diagnosing a slow or stuck local sync with py-spy CPU profiling.
- sdk-reference.md and the generator workflow now give concrete logging-milestone guidance (by record count, by entity/table, or by elapsed time) so long-running syncs don't go silent long enough to look hung.
- Documented `op.error()`/`op.warning()` in sdk-reference.md's operations table, including the distinction from `log.error()`/`log.warning()` (log-only, no dashboard alert) and a retry/warn-and-continue/fail-fast response table; mirrored into the generator workflow and evaluate-connector's checklist.
- Documented Unstructured File Uploads (`FileUpload`, `op.upsert(..., file=...)`), Connector Memory Management (common causes, fetch-process-checkpoint pattern, `tracemalloc`/`psutil` local measurement), Proxy Agent, and Custom Database Drivers in sdk-reference.md.
- test-connector adds guidance for diagnosing high local memory usage (`tracemalloc`/`psutil`), alongside the existing py-spy profiling guidance.
- Documented destination table/column name normalization in sdk-reference.md and the generator workflow, and added an evaluate-connector check for schema/upsert table-name mismatches that silently create duplicate or wrongly-merged destination tables.
- Added a `--no-configuration` flag to `deploy_connector.py` so a code-only redeploy can skip pushing the local `configuration.json` — it strips an inherited `FIVETRAN_CONFIGURATION` environment variable, and temporarily renames the local `configuration.json` out of the way within the same project directory for the deploy subprocess (since `fivetran deploy` auto-loads it from its working directory even without `--configuration`), restoring it afterward via a normal exit path plus an atexit/SIGTERM safety net that terminates and waits for the deploy subprocess before restoring the file, so a SIGTERM sent only to the wrapper (not its process group) can't orphan an in-progress deploy or expose local configuration while it's still running. Kept in the same directory rather than a shared system temp path, so a same-filesystem rename never risks changing file permissions on a credential-bearing file, and so the original is trivially recoverable under an obvious name if the process is ever killed before it can restore automatically. Documented in deploy-connector as the safe way to redeploy without overwriting production configuration.

### fivetran-connector-sdk-tools 2026.9.12.1

- Centralized example discovery in sdk-reference.md to eliminate duplication across agent and workflow documentation.
- Replaced hardcoded URLs and file paths in connector-fixer, connector-generator, and connector-validator agents with topic-based guidance that defers to a single source of truth.
- Removed redundant sections from agents and workflows, streamlining maintenance and reducing outdated reference links.

## July 2026

### fivetran-connector-sdk-tools 2026.7.8.1

- Supports AI-assisted connector development in Claude Code, Codex CLI, Gemini CLI, GitHub Copilot CLI, and GitHub Copilot IDE integrations installed from source.
- Provides workflows to build, test, deploy, evaluate, fix, and migrate connectors using coding agents.
- Includes migration support for Fivetran Functions connectors, Meltano extractors or Singer taps, and Airbyte source connectors.
- Includes local tools for secure configuration entry, local connector runs, and deployment to Fivetran.
- Updated Claude Code, Codex CLI, Gemini CLI, and GitHub Copilot plugin manifests to version `2026.7.8.1`.
