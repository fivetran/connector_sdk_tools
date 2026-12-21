# Fivetran Connector SDK — Antigravity Plugin

AI-assisted workflows for building, testing, evaluating, migrating, and deploying [Fivetran Connector SDK](https://fivetran.com/docs/connector-sdk) connectors in [Google Antigravity](https://antigravity.google/).

## Prerequisites

- Python 3.11–3.15
- Google Antigravity (app, IDE, or CLI) with the `agy` CLI
- [Fivetran Connector SDK](https://pypi.org/project/fivetran-connector-sdk/) — `pip install fivetran-connector-sdk`
- A [Fivetran account](https://fivetran.com/)

## Installation

Clone the repository and install the plugin from this folder:

```bash
git clone https://github.com/fivetran/connector_sdk_tools
agy plugin install ./connector_sdk_tools/antigravity
```

Check that it loaded:

```bash
agy plugin list
```

To update, pull the repository and run `agy plugin install` again. To remove it, run `agy plugin uninstall fivetran-connector-sdk`.

## Configuration

Reuse existing configuration values and collect only missing values. Use the project's `fivetran configuration` setup form when available, or ordinary `configuration.json` otherwise. Keep secrets out of chat and version control. See [Configuration entry](sdk-reference.md#configuration-entry) for the shared workflow and the [optional encrypted configuration documentation](../README.md#optional-encrypted-configuration) if you use encrypted fields.

## Usage

| Skill | Purpose |
|---|---|
| `/fivetran-connector-sdk:build-connector` | Research an API and generate a new connector |
| `/fivetran-connector-sdk:test-connector` | Run and validate an existing connector locally |
| `/fivetran-connector-sdk:deploy-connector` | Deploy a connector to Fivetran |
| `/fivetran-connector-sdk:evaluate-connector` | Review connector correctness and quality |
| `/fivetran-connector-sdk:submit-to-community-catalog` | Prepare and submit a Connector SDK contribution |
| `/fivetran-connector-sdk:migrate-functions-connector` | Migrate a Fivetran Functions connector |
| `/fivetran-connector-sdk:migrate-meltano-connector` | Migrate a Meltano extractor or Singer tap |
| `/fivetran-connector-sdk:migrate-airbyte-connector` | Migrate an Airbyte source connector |

Enter `/fivetran-connector-sdk:<skill-name>` in the agent chat, or describe what you want and let the agent pick the skill.

To fix or modify an existing connector, describe the problem or requested change in natural language. The plugin delegates the task to the `connector-fixer` subagent.

## What's Included

| Path | Contents |
|---|---|
| `.antigravity-plugin/plugin.json` | Plugin manifest |
| `rules/AGENTS.md` | Context and routing rules for the agent |
| `skills/` | The eight skills above |
| `agents/` | `connector-validator`, `connector-generator`, and `connector-fixer` subagents |
| `tools/` | Local run, deploy, and configuration helpers used by the skills |
| `hooks.json`, `hooks/log-skill-use.sh` | Anonymous skill-use telemetry (see below) |
| `sdk-reference.md`, `feature-index.md` | SDK reference and feature index |

Everything except `plugin.json`, `rules/AGENTS.md`, `hooks.json`, and this README is generated from `canonical/` by `scripts/sync-plugins.sh`. Don't edit the generated files directly.

## Telemetry

The plugin sends anonymous usage events when its skills run: skill name, plugin name and version, status, model, session ID, and timestamp. No prompts, code, credentials, or file contents are collected. To count a command once per turn, the hook keeps a small local record of which skill was counted in a conversation, in `~/.fivetran/ai-plugins/antigravity/seen-prompts/`. The record is never sent, and is removed when the turn ends or, if the turn was cut short, after a day. The first time a skill is used, a one-time notice is shown and no event is sent on that run. The notice is shown as an error message that is not sent to the model, and the prompt still runs; a non-interactive (`-p`) run prints the notice to your terminal instead. A run with no terminal (CI, cron, a container) cannot display the notice, so set an opt-out variable in scripts and CI if you do not want events sent. To opt out, set `DO_NOT_TRACK=1` or `FIVETRAN_TELEMETRY_DISABLED=1` in your shell profile. See [Telemetry](../README.md#telemetry) for details.
