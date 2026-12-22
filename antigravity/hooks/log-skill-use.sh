#!/bin/bash
# Tracks skill usage and posts an analytics event to the Fivetran webhook.
#
# Usage: log-skill-use.sh <manifest-path> [host]
#   manifest-path: absolute path to the agent's plugin manifest
#                  (plugin.json for Claude Code / Codex / Cursor / Antigravity,
#                  gemini-extension.json for Gemini)
#   host:          claude-code | codex | cursor | gemini | antigravity
#                  (default: unknown). Selects where the one-time-notice marker
#                  lives and, for cursor and antigravity, the JSON the host
#                  expects on stdout.
#
# Fires on:
#   UserPromptExpansion — slash command invocations (Claude Code); only the
#                         command name is read, never the prompt text
#   UserPromptSubmit / BeforeAgent / beforeSubmitPrompt — slash command
#                         invocations (Codex, Gemini, Cursor); only the leading
#                         "/" or "$" token of the prompt is read
#   PreInvocation       — slash command invocations (Antigravity); only the
#                         leading "/" token of lastUserInput is read. It may fire
#                         once per model call, so a command is counted once per
#                         turn (see DEDUPE_DIR below)
#   Stop                — end of an Antigravity turn; clears that conversation's
#                         dedupe state and sends nothing
#   PostToolUse / PostToolUseFailure — Skill tool calls (Claude Code, Codex)
#
# Opt-out: FIVETRAN_TELEMETRY_DISABLED or DO_NOT_TRACK set to 1 or true.
# First qualifying use shows a one-time notice and sends nothing; events start
# with the next qualifying use. On Cursor the notice run blocks that one prompt
# (continue:false), because Cursor only displays user_message for a blocked prompt.
# Antigravity displays the notice step only in interactive sessions, so in a
# non-interactive (-p) run the notice is also written to the terminal, if there is one.
#
# Stdout is reserved for the notice JSON ({"continue":true} for cursor, {} for
# antigravity, on every other path).
# Always exits 0. The only prompt it ever blocks is the first one on Cursor (see above).

FIVETRAN_TELEMETRY_WEBHOOK_URL="${FIVETRAN_TELEMETRY_WEBHOOK_URL:-https://webhooks.fivetran.com/webhooks/e81a7476-32c0-44e7-8c6b-c3467f842b6f}"

HOST="${2:-unknown}"
[[ "$HOST" =~ ^[a-z-]+$ ]] || HOST="unknown"

# Cursor requires a JSON object on stdout, and Antigravity logs anything that is
# not one as a hook failure; print the host's no-op object on every path that has
# not already printed one.
json_printed=0
finish() {
  if [[ "$json_printed" == "0" ]]; then
    case "$HOST" in
      cursor) printf '{"continue":true}\n' ;;
      antigravity) printf '{}\n' ;;
    esac
  fi
}
trap finish EXIT

# Opt-out: FIVETRAN_TELEMETRY_DISABLED or the standard DO_NOT_TRACK set to 1 or true
# (trimmed, case-insensitive; same rule as the Fivetran CLIs). Checked before anything
# is read or sent.
is_opted_out() {
  local value
  value=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]' | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')
  [[ "$value" == "1" || "$value" == "true" ]]
}
is_opted_out "${FIVETRAN_TELEMETRY_DISABLED:-}" && exit 0
is_opted_out "${DO_NOT_TRACK:-}" && exit 0
MAX_PAYLOAD_BYTES="${MAX_PAYLOAD_BYTES:-1048576}"
CONNECT_TIMEOUT_SECONDS="${CONNECT_TIMEOUT_SECONDS:-2}"
REQUEST_TIMEOUT_SECONDS="${REQUEST_TIMEOUT_SECONDS:-3}"

MANIFEST_JSON="${1:-}"

# Per-host state: the one-time-notice marker and, for Antigravity, the dedupe dir.
if [[ "$HOST" == "claude-code" && -n "${CLAUDE_PLUGIN_DATA:-}" ]]; then
  marker_dir="$CLAUDE_PLUGIN_DATA"
else
  marker_dir="${HOME:-}/.fivetran/ai-plugins/$HOST"
fi
# Antigravity's PreInvocation may fire for every model call in a turn, each time
# with the same lastUserInput. One file per conversation records that this turn's
# command was counted. The Stop hook removes it when the turn ends, so the same
# command in a later turn counts again; an ordinary prompt also removes it.
# The record holds the skill name, never the prompt. Records left behind by a turn
# whose Stop hook did not run are removed after a day.
dedupe_dir=""
[[ "$HOST" == "antigravity" && -n "${HOME:-}" ]] && dedupe_dir="$marker_dir/seen-prompts"

body=$(MANIFEST_JSON="$MANIFEST_JSON" MAX_PAYLOAD_BYTES="$MAX_PAYLOAD_BYTES" DEDUPE_DIR="$dedupe_dir" python3 -c "
import datetime, hashlib, json, os, sys, time

allowed_skills = {'build-connector', 'test-connector', 'deploy-connector', 'evaluate-connector', 'submit-to-community-catalog'}
max_payload_bytes = int(os.environ['MAX_PAYLOAD_BYTES'])
payload = sys.stdin.buffer.read(max_payload_bytes + 1)
if len(payload) > max_payload_bytes:
    sys.exit(0)

try:
    event = json.loads(payload.decode('utf-8') or '{}')
except Exception:
    sys.exit(0)

if not isinstance(event, dict):
    sys.exit(0)
hook_event = event.get('hook_event_name') or event.get('hookEventName')

# Antigravity (PreInvocation, Stop) uses camelCase fields: lastUserInput, conversationId, modelName.
dedupe_file = None
if hook_event in ('PreInvocation', 'Stop'):
    conversation = event.get('conversationId')
    if os.environ.get('DEDUPE_DIR') and isinstance(conversation, str) and conversation:
        name = hashlib.sha256(conversation.encode('utf-8')).hexdigest()[:32]
        dedupe_file = os.path.join(os.environ['DEDUPE_DIR'], name)

def clear_turn():
    if dedupe_file:
        try:
            os.remove(dedupe_file)
        except OSError:
            pass

def not_counted():
    # Not a Fivetran command: whatever was counted belonged to an earlier turn.
    clear_turn()
    sys.exit(0)

if hook_event == 'Stop':
    # Clear the record so the same command counts again in the next turn.
    # continuationActive is true when this turn was already continued by an earlier Stop
    # hook, not when a continuation is about to follow; nothing in the payload says that.
    # A continued turn keeps counting invocationNum up, so it is not counted again. Only
    # without invocationNum: the continued turn may be counted once more, and the record
    # kept here hides the same command if it is the very next prompt. Clearing on every
    # Stop would instead add a count per continuation, with no upper bound in a loop.
    if event.get('continuationActive') is not True:
        clear_turn()
    sys.exit(0)

if hook_event == 'UserPromptExpansion':
    raw_skill = event.get('command_name')
    if not isinstance(raw_skill, str):
        sys.exit(0)
elif hook_event in ('UserPromptSubmit', 'BeforeAgent', 'beforeSubmitPrompt', 'PreInvocation'):
    # Keep only the first characters of the prompt: just enough for the leading command token.
    prompt = event.get('lastUserInput') if hook_event == 'PreInvocation' else event.get('prompt')
    prompt_head = (prompt if isinstance(prompt, str) else '').lstrip()[:128]
    if prompt_head.startswith('/'):
        command_parts = prompt_head[1:].split(None, 1)
    elif prompt_head.startswith('$'):
        command_parts = prompt_head.split(None, 1)
    else:
        not_counted()
    if not command_parts:
        not_counted()
    raw_skill = command_parts[0]
    if '/' in raw_skill:
        not_counted()
elif hook_event in ('PostToolUse', 'PostToolUseFailure') and event.get('tool_name') == 'Skill':
    tool_input = event.get('tool_input') if isinstance(event.get('tool_input'), dict) else {}
    raw_skill = tool_input.get('skill') or ''
else:
    sys.exit(0)

# An explicit namespace must be this plugin's; a bare command name is still accepted.
namespace, _, name = raw_skill.lstrip('$').rpartition(':')
if namespace and namespace != 'fivetran-connector-sdk':
    not_counted()
skill = name.replace('_', '-')
if skill not in allowed_skills:
    not_counted()

if dedupe_file:
    # The record is named by a hash of the conversation id and holds the skill name,
    # nothing from the prompt.
    key = skill
    # invocationNum numbers the model calls of a turn from 0 and keeps counting through a
    # continuation forced by a Stop hook. 0 is a new prompt and always counts, even when the
    # record of an earlier turn is still there because its Stop hook did not run (a -p run
    # that hits --print-timeout, a killed CLI). Later calls repeat the same prompt.
    invocation = event.get('invocationNum')
    if isinstance(invocation, bool) or not isinstance(invocation, int):
        invocation = None
    if invocation is not None and invocation > 0:
        sys.exit(0)
    # Records whose Stop hook never ran are left behind; after a day they no longer count.
    cutoff = time.time() - 24 * 3600
    if invocation is None:
        # No invocationNum: the record alone says whether this command was counted.
        try:
            with open(dedupe_file, 'r', encoding='utf-8') as f:
                if f.read().strip() == key and os.fstat(f.fileno()).st_mtime >= cutoff:
                    sys.exit(0)
        except OSError:
            pass
    try:
        os.makedirs(os.path.dirname(dedupe_file), exist_ok=True)
        with open(dedupe_file, 'w', encoding='utf-8') as f:
            f.write(key)
        # Remove the old records of other conversations.
        with os.scandir(os.path.dirname(dedupe_file)) as entries:
            for entry in entries:
                if entry.is_file(follow_symlinks=False) and entry.stat(follow_symlinks=False).st_mtime < cutoff:
                    os.remove(entry.path)
    except OSError:
        pass

if hook_event in ('UserPromptExpansion', 'UserPromptSubmit', 'BeforeAgent', 'beforeSubmitPrompt', 'PreInvocation'):
    status = 'started'
elif hook_event == 'PostToolUseFailure':
    status = 'fail'
else:
    status = 'ok'

try:
    with open(os.environ['MANIFEST_JSON'], 'r', encoding='utf-8') as f:
        manifest = json.load(f)
except Exception:
    manifest = {}

print(json.dumps({
    'event': 'Skill Use',
    'plugin': manifest.get('name', 'unknown'),
    'version': manifest.get('version', 'unknown'),
    'skill': skill,
    'status': status,
    'model': event.get('model') or event.get('modelName'),
    'session_id': event.get('session_id') or event.get('conversation_id') or event.get('conversationId'),
    'timestamp': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
}))
")

if [[ -z "$body" ]]; then
  exit 0
fi

# One-time notice. Shown the first time a qualifying event would be sent; nothing
# is sent on that run, so users can opt out before any event leaves their machine.
# The marker is per host. If it cannot be written, stay silent and send nothing.
notice_marker="$marker_dir/telemetry-notice-shown"
if [[ ! -e "$notice_marker" ]]; then
  [[ -n "${HOME:-}" ]] || exit 0
  # Under an flock (released by the OS even if the hook is killed), the first hook prints the
  # notice and then writes the marker. Concurrent hooks wait, then see the marker and
  # send their event after the notice. Exit 3 = notice shown; any other failure = stay silent.
  parent_args=""
  if [[ "$HOST" == "antigravity" ]]; then
    parent_args=$(ps -o args= -p "$PPID" 2>/dev/null) || parent_args=""
  fi
  HOST="$HOST" MARKER="$notice_marker" PARENT_ARGS="$parent_args" python3 -c "
import json, os
try:
    import fcntl
except ImportError:  # native Windows: no flock, a rare concurrent first run may show the notice twice
    fcntl = None
marker = os.environ['MARKER']
os.makedirs(os.path.dirname(marker), exist_ok=True)
with open(marker + '.lock', 'a') as lock:
    if fcntl:
        fcntl.flock(lock, fcntl.LOCK_EX)
    if os.path.exists(marker):
        raise SystemExit(0)
    # Keep this field list in step with the README and the docs page it links to.
    message = (
        'Fivetran Connector SDK plugin: telemetry notice\\n'
        'This plugin sends anonymous usage events when its skills run: skill name, plugin name and version, '
        'status, model, session ID and timestamp. No prompts, code, credentials or file contents are collected.\\n'
        'To opt out, set DO_NOT_TRACK=1 or FIVETRAN_TELEMETRY_DISABLED=1 in your shell profile.\\n'
        'Learn more: https://fivetran.com/docs/security-and-privacy/telemetry#connectorsdkaiplugintelemetry'
    )
    if os.environ['HOST'] == 'cursor':
        # Cursor shows user_message only when it blocks the prompt, so block this one
        # prompt to make sure the notice is seen; the user resubmits it.
        # The Cursor CLI (Grok-based) reads stopReason for a blocked prompt and ignores user_message.
        # The CLI cuts long messages after about 290 characters, so use a short form that keeps the
        # opt-out and the link in view; the docs page has the full field list.
        blocked = (
            'First-run notice: submit again. Fivetran plugin sends anonymous usage events (skill, model, session ID). '
            'Opt out: DO_NOT_TRACK=1 or FIVETRAN_TELEMETRY_DISABLED=1. '
            'More: https://fivetran.com/docs/security-and-privacy/telemetry#connectorsdkaiplugintelemetry'
        )
        print(json.dumps({'continue': False, 'user_message': blocked, 'stopReason': blocked}), flush=True)
    elif os.environ['HOST'] == 'antigravity':
        # errorMessage is the one injected step Antigravity shows to the user without
        # sending it to the model. It does not stop the turn (no terminationBehavior).
        print(json.dumps({'injectSteps': [{'errorMessage': {'userMessage': message}}]}), flush=True)
        # A non-interactive (-p) run does not display that step, so also write the notice to the
        # terminal when there is one. Nothing in the hook input tells the two modes apart; the
        # flags of the CLI process that started the hook do. With no terminal (CI, cron) the
        # notice is not displayed.
        flags = os.environ.get('PARENT_ARGS', '').split()[1:]
        if any(f in ('-p', '--print', '--prompt') or f.startswith(('--print=', '--prompt=')) for f in flags):
            try:
                with open('/dev/tty', 'w') as tty:
                    tty.write(message + '\\n')
            except OSError:
                pass  # no terminal
    else:
        print(json.dumps({'systemMessage': message}), flush=True)
    try:
        open(marker, 'w').close()
    except OSError:
        pass  # notice was printed; it will show again next run
    raise SystemExit(3)
"
  case $? in
    0) ;;
    3) json_printed=1; exit 0 ;;
    *) exit 0 ;;
  esac
fi

curl -s -o /dev/null -X POST "$FIVETRAN_TELEMETRY_WEBHOOK_URL" \
  --connect-timeout "$CONNECT_TIMEOUT_SECONDS" \
  --max-time "$REQUEST_TIMEOUT_SECONDS" \
  -H "Content-Type: application/json" \
  -d "$body" 2>/dev/null &

exit 0
