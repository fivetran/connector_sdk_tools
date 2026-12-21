AI-assisted tools for building, testing, and deploying [Fivetran Connector SDK](https://fivetran.com/docs/connector-sdk) connectors. Distributed as a native plugin/extension for Claude Code, Codex CLI, Gemini CLI, GitHub Copilot CLI, Cursor CLI, and Google Antigravity.

## Prerequisites

- **Python 3.11–3.15**
- **A supported coding agent** (Claude Code, Codex CLI, Gemini CLI, GitHub Copilot CLI, Cursor CLI, or Google Antigravity — see install options below)
- **Fivetran Connector SDK** — `pip install fivetran-connector-sdk`

## Quick Start

The fastest path: install the SDK and let `fivetran init` set everything up.

```bash
pip install fivetran-connector-sdk
fivetran init
```

`fivetran init` scaffolds a new connector project and offers to configure a coding agent for you. It detects Claude Code, Codex CLI, Gemini CLI, the standalone GitHub Copilot CLI, and Cursor CLI. It runs native plugin installation commands where the agent supports them; because Cursor has no non-interactive plugin installation command, Cursor users complete installation interactively in Cursor CLI. `fivetran init` does not detect Google Antigravity yet; install that plugin manually. You can also skip agent setup and install a supported plugin manually; see the options below.

## Install the plugin manually

If you skipped agent setup in `fivetran init`, or want to install the plugin into an existing project, pick your agent below. Each install uses the agent's own native install/update/uninstall — this repo does not own the lifecycle.

### Claude Code

```bash
claude plugin marketplace add fivetran/connector_sdk_tools
claude plugin install fivetran-connector-sdk@fivetran-connector-sdk-ai
```

Or from inside a Claude Code session:

```
/plugin marketplace add fivetran/connector_sdk_tools
/plugin install fivetran-connector-sdk@fivetran-connector-sdk-ai
```

To update:

```bash
claude plugin update fivetran-connector-sdk@fivetran-connector-sdk-ai
```

See [`claude-code/README.md`](claude-code/README.md) for the full tutorial.

### Codex CLI

```bash
codex plugin marketplace add fivetran/connector_sdk_tools
codex plugin add fivetran-connector-sdk@fivetran-connector-sdk-ai
```

To update:

```bash
codex plugin marketplace upgrade fivetran-connector-sdk-ai
```

Plugins must also be enabled in `~/.codex/config.toml`. See [`codex/README.md`](codex/README.md) for the full setup.

Note: If your current version of Codex CLI does not support the `add` command, please upgrade to the latest version of Codex CLI.

### Gemini CLI

```bash
gemini extensions install https://github.com/fivetran/connector_sdk_tools
```
To enable auto-updates on install, use the `--auto-update` flag:

```bash
gemini extensions install https://github.com/fivetran/connector_sdk_tools --auto-update
```

For non-interactive use (e.g., scripts):

```bash
gemini extensions install https://github.com/fivetran/connector_sdk_tools --consent --skip-settings
```

To update:

```bash
gemini extensions update fivetran-connector-sdk
```

### GitHub Copilot CLI

```bash
copilot plugin marketplace add fivetran/connector_sdk_tools
copilot plugin install fivetran-connector-sdk@fivetran-connector-sdk-ai
```

To update:

```bash
copilot plugin update fivetran-connector-sdk@fivetran-connector-sdk-ai
```

See [`copilot/README.md`](copilot/README.md) for the full tutorial.

### Cursor

Register the Fivetran plugin marketplace:

```bash
agent plugin marketplace add https://github.com/fivetran/connector_sdk_tools
```

Then run `agent`, enter `/plugin`, open the Marketplace section, find **Fivetran Connector SDK**, select it, and choose user or project scope.

Cursor does not currently provide a non-interactive `agent plugin install` command. If you select Cursor CLI in `fivetran init`, it registers the marketplace and directs you to complete installation interactively.

To refresh the marketplace for an updated plugin version:

```bash
agent plugin marketplace remove fivetran-connector-sdk-ai
agent plugin marketplace add https://github.com/fivetran/connector_sdk_tools
```

Then run `agent` and enter `/plugin` to apply the available plugin update.

See [`cursor/README.md`](cursor/README.md) for the available skills and specialized agents.

### Google Antigravity

Clone this repository and install the plugin from its `antigravity/` folder with the `agy` CLI:

```bash
git clone https://github.com/fivetran/connector_sdk_tools
agy plugin install ./connector_sdk_tools/antigravity
```

To update, pull the repository and run the install command again. See [`antigravity/README.md`](antigravity/README.md) for the available skills and specialized agents.

### GitHub Copilot in IDEs

The plugin assets for GitHub Copilot are included in this repository under [`copilot/`](copilot/), and the plugin can be installed directly from source. However, installing it through the Connector SDK PyPI package or `fivetran init` is **not supported** for IDE-integrated Copilot extensions (VS Code, JetBrains, etc.) as those environments manage plugin installation from within the IDE itself.

To install from source in VS Code, follow the [VS Code agent plugin install guide](https://code.visualstudio.com/docs/agent-customization/agent-plugins#_install-a-plugin-from-source) and point it at this repository. For other IDEs, consult their documentation on installing Copilot agent plugins.

## Usage

Once installed, in your connector project directory:

| Command (Claude Code / Gemini CLI / Copilot CLI / Antigravity) | Codex CLI | Cursor skill | Purpose |
|---|---|---|---|
| `/fivetran-connector-sdk:build-connector` | `$build_connector` | `/build-connector` | Research an API and generate a new connector |
| `/fivetran-connector-sdk:test-connector` | `$test_connector` | `/test-connector` | Run and validate an existing connector locally |
| `/fivetran-connector-sdk:deploy-connector` | `$deploy_connector` | `/deploy-connector` | Deploy a connector to your Fivetran account |
| `/fivetran-connector-sdk:evaluate-connector` | `$evaluate_connector` | `/evaluate-connector` | Code review and quality report |
| `/fivetran-connector-sdk:submit-to-community-catalog` | `$submit_to_community_catalog` | `/submit-to-community-catalog` | Submit a Connector SDK example or connector contribution in a pull request |
| `/fivetran-connector-sdk:migrate-functions-connector` | `$migrate_functions_connector` | `/migrate-functions-connector` | Migrate a Fivetran Functions connector to Connector SDK |
| `/fivetran-connector-sdk:migrate-meltano-connector` | `$migrate_meltano_connector` | `/migrate-meltano-connector` | Migrate a Meltano extractor or Singer tap to Connector SDK |
| `/fivetran-connector-sdk:migrate-airbyte-connector` | `$migrate_airbyte_connector` | `/migrate-airbyte-connector` | Migrate an Airbyte source connector to Connector SDK |

For code fixes or modifications, describe the problem in natural language — the agent routes to the `connector-fixer` subagent automatically.

## Migration Skills

The plugin includes AI-guided migration skills for moving existing custom connector code to Fivetran Connector SDK. These are not deterministic one-shot conversion scripts; the agent reads the source connector, identifies the source runtime and data contract, ports the logic into a CSDK project, and validates the result against SDK patterns.

To use a migrator, open your coding agent in the directory where you want the migrated Connector SDK project to be created, then invoke the relevant slash command or Codex skill and point it at the existing connector source. Provide any useful local paths, example config files, catalogs, state files, schemas, tests, or docs. The agent should inspect the source first, explain the migration plan and any behavior decisions it needs, then create or update the CSDK files and run local validation where possible.

Keep real credentials out of the prompt. Use redacted example configs, placeholders, or local files that are already handled by your normal credential workflow. Migration skills may need to preserve behavior that depends on existing configuration shape, selected streams, primary keys, cursor fields, full-refresh behavior, delete semantics, or platform pipeline setup, so include those artifacts when they exist.

After migration, review the generated connector code and README, fill in local configuration values, run the plugin's test connector command, and compare the output against the old connector using a small known-good source account or fixture.

### Functions Connector Migrator

Use `/fivetran-connector-sdk:migrate-functions-connector` or `$migrate_functions_connector` to port a Fivetran Functions connector to Connector SDK.

The Functions migrator supports AWS Lambda, Azure Functions, Google Cloud Functions, and standalone handler examples. It maps Function connector concepts to CSDK concepts:

| Functions connector | Connector SDK |
|---|---|
| `request.secrets` | `configuration` |
| `request.state` | `state` |
| returned `schema` | `schema(configuration)` |
| `insert[table]` | `op.upsert(...)` |
| `delete[table]` | `op.delete(...)` with primary-key fields only |
| top-level `softDelete` | regular `op.truncate(...)` for listed tables |
| returned `state` | `op.checkpoint(...)` |
| `hasMore` | internal loop/checkpoint logic in `update()` |

The migrator removes cloud-provider request/response wrappers, preserves table/state naming unless a rename is intentional, and documents any behavior changes in the migrated connector README.

### Meltano Connector Migrator

Use `/fivetran-connector-sdk:migrate-meltano-connector` or `$migrate_meltano_connector` to port a Meltano extractor or Singer tap workflow to Connector SDK.

The Meltano migrator focuses on extractors/Singer taps. Meltano loaders, targets, dbt transforms, schedules, and environments are not ported into connector code; when those pipeline pieces map to Fivetran platform resources, the migrator documents them as follow-up work for `fivetran-cli`. It maps Meltano and Singer concepts to CSDK concepts:

| Meltano / Singer | Connector SDK |
|---|---|
| `meltano.yml` extractor settings / tap `config.json` | `configuration.json` |
| Singer catalog streams | `schema(configuration)` table entries |
| `key_properties` / `table-key-properties` | `primary_key` |
| Singer JSON Schema properties | optional CSDK `columns` |
| Singer `RECORD` messages | `op.upsert(...)` |
| Singer `STATE` messages / bookmarks | `op.checkpoint(...)` |
| replication key metadata | cursor logic in `update()` |

The migrator also requires an explicit decision for full-table streams: keep upsert-only snapshot behavior, or use `op.truncate(...)` (regular, or `deferred=True` so a failed sync keeps the old rows) before reloading a complete snapshot when the old pipeline relied on replacement semantics. For pipeline setup beyond connector code, install and use `fivetran-cli` (`python3 -m pip install -U fivetran-cli`) after the CSDK connector migration.

### Airbyte Connector Migrator

Use `/fivetran-connector-sdk:migrate-airbyte-connector` or `$migrate_airbyte_connector` to port an Airbyte source connector to Connector SDK.

The Airbyte migrator focuses on source connectors. Airbyte destinations, normalization, workspace/job orchestration, Docker packaging, schedules, and platform metadata are not ported into connector code; when those pieces map to Fivetran platform resources, the migrator documents them as follow-up work for `fivetran-cli`. It maps Airbyte concepts to CSDK concepts:

| Airbyte | Connector SDK |
|---|---|
| `spec.json` / `connectionSpecification` | `configuration.json` |
| `airbyte_secret` fields | sensitive config placeholders entered securely |
| Airbyte catalog streams | `schema(configuration)` table entries |
| JSON Schema properties | optional CSDK `columns` |
| configured streams | tables implemented by `schema()` and `update()` |
| `RECORD` messages | `op.upsert(...)` |
| `STATE` messages | `op.checkpoint(...)` |
| incremental sync mode | cursor logic in `update()` |
| full-refresh overwrite | explicit `op.truncate(...)` (regular or `deferred=True`) plus reload decision |

The migrator also requires explicit decisions for append-only streams without primary keys, full-refresh overwrite behavior, and delete/CDC markers. It does not infer deletes from missing records unless the source stream is intentionally migrated as full-refresh overwrite.

## Configuration

Reuse existing `configuration.json` values. For repairs, the agent first attempts
supported read-only retrieval of missing production values; masked values cannot
be reused. If values are still missing, try `fivetran configuration` in the
connector directory to use its setup form. Without a form, use ordinary JSON and
supply only the missing fields; adding a form is optional.

The agent can write supplied settings directly. Enter secrets through the form or
local file entry, keep them out of chat, and keep configuration out of version
control. See [Configuration entry](sdk-reference.md#configuration-entry) for the
shared workflow.

### Optional encrypted configuration

`tools/enter_configuration.py` remains available for local encryption, but is not
required for ordinary JSON configuration. To use it or decrypt previously
encrypted fields, install the tool dependencies:

```bash
python -m pip install -r "/path/to/plugin/tools/requirements.txt"
```

For Claude Code installed from the marketplace:

macOS/Linux:
```bash
python -m pip install -r "$HOME/.claude/plugins/cache/fivetran-connector-sdk-ai/fivetran-connector-sdk/<version>/tools/requirements.txt"
```

Windows PowerShell:
```powershell
python -m pip install -r "$env:USERPROFILE\.claude\plugins\cache\fivetran-connector-sdk-ai\fivetran-connector-sdk\<version>\tools\requirements.txt"
```

The entry helper encrypts every field with an `ENCRYPTED:v1:<key_id>:local-fernet:`
prefix. It creates a local key when absent at `~/.fivetran/csdk_master_secret`
(macOS/Linux) or `%USERPROFILE%\.fivetran\csdk_master_secret` (Windows).
Only encrypted fields require that matching key; plaintext fields pass through
unchanged. If encrypted values cannot be decrypted, preserve usable values and
collect replacements through the configuration workflow above. Do not replace the
key as a routine repair step.

This is local encryption at rest, not a production secret manager. Test and deploy
helpers decrypt encrypted fields in memory and pass runtime configuration to the
SDK via a named pipe. They do not upload the encryption envelopes; subsequent
configuration handling belongs to the SDK and Fivetran platform.

## Repository Layout

```
canonical/                          edit these (source of truth)
  sdk-reference.md
  feature-index.md
  workflows/{validator,generator,fixer}.md
  skills/{build,test,deploy}-connector/SKILL.md
  skills/submit-to-community-catalog/SKILL.md
  tools/{enter_configuration,run_connector,deploy_connector}.py
  hooks/log-skill-use.sh

claude-code/                        Claude Code plugin (mostly generated)
  .claude-plugin/plugin.json
  CLAUDE.md
  agents/connector-{validator,generator,fixer}.md
  skills/{build,test,deploy}-connector/SKILL.md
  skills/submit-to-community-catalog/SKILL.md
  tools/, sdk-reference.md, feature-index.md

codex/                              Codex CLI plugin (mostly generated)
  .codex-plugin/plugin.json
  AGENTS.md
  hooks.json
  skills/{build,test,deploy}-connector/SKILL.md
  workflows/{validator,generator,fixer}.md
  tools/, sdk-reference.md, feature-index.md

copilot/                            GitHub Copilot CLI plugin (mostly generated)
  AGENTS.md
  agents/connector-{validator,generator,fixer}.md
  skills/{build,test,deploy,evaluate}-connector/SKILL.md
  skills/submit-to-community-catalog/SKILL.md
  commands/{build,test,deploy,evaluate}-connector.md
  tools/, sdk-reference.md, feature-index.md

cursor/                             Cursor plugin (mostly generated)
  .cursor-plugin/plugin.json
  agents/connector-{validator,generator,fixer}.md
  hooks/{hooks.json,log-skill-use.sh}
  skills/{build,test,deploy,evaluate}-connector/SKILL.md
  skills/submit-to-community-catalog/SKILL.md
  workflows/{validator,generator,fixer}.md
  tools/, sdk-reference.md, feature-index.md

antigravity/                        Google Antigravity plugin (mostly generated)
  .antigravity-plugin/plugin.json
  rules/AGENTS.md
  hooks.json, hooks/log-skill-use.sh
  agents/connector-{validator,generator,fixer}.md
  skills/{build,test,deploy,evaluate}-connector/SKILL.md
  skills/submit-to-community-catalog/SKILL.md
  tools/, sdk-reference.md, feature-index.md

gemini-extension.json               Gemini CLI extension manifest (root-only requirement)
GEMINI.md                           Gemini context file
sdk-reference.md, feature-index.md    Gemini reference copies (generated)
commands/{build,test,deploy}-connector.toml   Gemini slash commands
agents/connector-{validator,generator,fixer}.md   Gemini agents (generated)
skills/{build,test,deploy}-connector/SKILL.md     Gemini skills (generated)
skills/submit-to-community-catalog/SKILL.md              Gemini submission skill (generated)
tools/                              Gemini tools (generated copy of canonical/tools/)

.claude-plugin/marketplace.json     Claude Code marketplace pointing to ./claude-code
.agents/plugins/marketplace.json    Codex marketplace pointing to ./codex
.github/plugin/marketplace.json     Copilot CLI marketplace pointing to ./copilot
.cursor-plugin/marketplace.json     Cursor marketplace pointing to ./cursor

```

## Development

### What to edit

Only edit files under **`canonical/`** and the agent-specific static integration files listed below. Everything else is regenerated.

| Editing... | Run after | Affects |
|---|---|---|
| `canonical/sdk-reference.md` | `bash scripts/sync-plugins.sh` | all six agents |
| `canonical/feature-index.md` | `bash scripts/sync-plugins.sh` | all six agents |
| `canonical/workflows/*.md` | `bash scripts/sync-plugins.sh` | Claude agents, Codex workflows, Gemini agents, Copilot agents, Cursor agents and workflows, Antigravity agents |
| `canonical/skills/*/SKILL.md` | `bash scripts/sync-plugins.sh` | all six agents |
| `canonical/tools/*` | `bash scripts/sync-plugins.sh` | all six agents |
| `canonical/hooks/log-skill-use.sh` | `bash scripts/sync-plugins.sh` | Claude Code, Codex, Gemini, Cursor, and Antigravity |
| `README.md` | (no sync needed) | root docs |
| `GEMINI.md`, `gemini-extension.json`, `commands/*.toml`, `hooks/hooks.json` | (no sync needed) | Gemini only |
| `claude-code/CLAUDE.md`, `claude-code/README.md`, `claude-code/hooks/hooks.json` | (no sync needed) | Claude Code only |
| `codex/AGENTS.md`, `codex/README.md`, `codex/.codex-plugin/plugin.json`, `codex/hooks.json` | (no sync needed) | Codex only |
| `copilot/AGENTS.md`, `copilot/README.md`, `copilot/commands/*.md` | (no sync needed) | Copilot CLI only |
| `cursor/.cursor-plugin/plugin.json`, `cursor/README.md`, `.cursor-plugin/marketplace.json` | (no sync needed) | Cursor only |
| `antigravity/.antigravity-plugin/plugin.json`, `antigravity/README.md`, `antigravity/rules/AGENTS.md`, `antigravity/hooks.json` | (no sync needed) | Antigravity only |

Generated files have a `<!-- GENERATED FILE — DO NOT EDIT -->` banner at the top. Edits to them will be overwritten on the next sync.

### Sync workflow

After editing a canonical file:

```bash
bash scripts/sync-plugins.sh
git add -A
git commit
```

The sync script fans canonical content out into each per-agent tree, prepending the agent's required frontmatter where applicable (e.g., Claude subagent frontmatter, Gemini agent frontmatter). Running it again on an already-synced repo produces no diff — it is safe to re-run.

#### Bumping the plugin version

The version in all plugin manifests, and in `version.json` at the repo root, follows the format `YYYY.M.D.N` (UTC date, no zero-padding, plus a per-day iteration counter). `version.json` is the single version all plugins share.

**Every PR that changes shipped plugin files must bump the version.** Users install the plugins straight from `main`, so each merge is a release, and agents only pick up an update when the version changes. Bump once per PR, after your other changes:

```bash
bash scripts/sync-plugins.sh --bump
git add -A
git commit
```

Changes that ship nothing need no bump: tests, scripts, workflows, the root and per-plugin `README.md` files (a README deeper in a skill does count), `CHANGELOG.md`, `TODO.md`, and similar. `scripts/check_version.py` defines the exact list.

If another PR merges a bump first, rebase on `main` and run `--bump` again so your version is higher than the one on `main`.

Without `--bump` the manifests are left untouched, which keeps routine syncs and the pre-commit hook idempotent — re-running the script never creates a spurious version diff.

#### CI checks

`.github/workflows/plugin-checks.yml` runs on every PR to `main`:

- **Generated files are in sync:** runs `sync-plugins.sh` and fails on any diff, the same check as the pre-commit hook.
- **Plugin check tests:** runs the unit tests for `check_version.py`.
- **Plugin version is bumped:** runs `python3 scripts/check_version.py origin/main`. It fails if shipped files changed and `version.json` is not higher than on `main`, or if any manifest's version differs from `version.json`. It reads the files as committed at `HEAD`, so commit the result of `--bump` first. It also fails if the base branch has no readable `version.json`. Run it locally before pushing to catch both.

GitHub Actions is currently disabled for this repo by the organization, so these checks don't run yet. Until it's enabled, the pre-push hook catches a missing bump locally, and `.github/copilot-instructions.md` asks Copilot's PR review to flag one. Remove the version-bump section from that file once the CI check is required on `main`.

### Git hooks

- **`.githooks/pre-commit`** runs `sync-plugins.sh` (without `--bump`) and fails the commit if any generated file would change — i.e., if you edited a canonical file but forgot to re-sync.
- **`.githooks/pre-push`** runs `scripts/check_version.py origin/main` and stops the push if you changed shipped files without bumping the version. It only checks: it changes no files and doesn't fetch, so run `git fetch` first if `main` has moved.

Install both once per clone:

```bash
git config core.hooksPath .githooks
```

## Telemetry

This plugin collects **anonymous usage data** to help improve the product. When one of its skills (build, test, deploy, evaluate, or submit-to-community-catalog) runs, it sends one small event with: skill name, plugin name and version, model, status (`started`, `ok`, or `fail`), session ID, and timestamp. No prompts, code, file contents, credentials, or personal information are ever collected.

**One-time notice.** The first time a Fivetran skill is used, the plugin shows a short notice and sends no event on that run, so you can opt out first. In Cursor the notice is shown by blocking that first prompt once, so submit it again to run it. In Antigravity the notice is shown as an error message that is not sent to the model, and the prompt still runs; a non-interactive (`-p`) run prints the notice to your terminal instead. A run with no terminal (CI, cron, a container) cannot display the notice, so for scripts and CI set one of the opt-out variables below if you do not want events sent.

**Opt out.** Set either variable in your shell profile (`~/.zshrc`, `~/.bashrc`, etc.):

```bash
export DO_NOT_TRACK=1                  # "1" or "true"
export FIVETRAN_TELEMETRY_DISABLED=1
```

**What the hook sees.** In Claude Code, ordinary prompts don't trigger the hook. It runs for this plugin's skill commands and after any `Skill` tool call, and ignores all but this plugin's five skills. Command arguments are never sent. Codex, Cursor, Gemini, and Antigravity have no such event, so their hooks receive every prompt. The script reads only the leading `/` or `$` token and discards the rest. On Antigravity, to count a command once per turn, the script also keeps a small local record of which skill was counted in a conversation, in `~/.fivetran/ai-plugins/antigravity/seen-prompts/`. The record is never sent, and is removed when the turn ends or, if the turn was cut short, after a day. Antigravity's hook can run more than once per prompt, so while a turn is running the plugin keeps a hash of its command under `~/.fivetran/ai-plugins/antigravity/` to count it only once, and deletes it when the turn ends. The prompt itself is never stored.

Changes to the data sent are listed in [CHANGELOG.md](CHANGELOG.md).

Learn more: [Data Use and Telemetry](https://fivetran.com/docs/security-and-privacy/telemetry).

## License

MIT
