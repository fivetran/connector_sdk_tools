"""Tests for canonical/hooks/log-skill-use.sh: opt-out, notice, events and bad input.

The hook runs as a subprocess with a stub `curl` first on PATH that records the
request body, so nothing touches the network.
"""

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "canonical/hooks/log-skill-use.sh"
CURL_STUB = '#!/bin/bash\nwhile [[ $# -gt 0 ]]; do\n  [[ "$1" == "-d" ]] && printf \'%s\\n\' "$2" >> "$CURL_LOG"\n  shift\ndone\n'
PAYLOAD_KEYS = {"event", "plugin", "version", "skill", "status", "model", "session_id", "timestamp",
                "actor_id"}
CLI_CONFIG = ".fivetran/connector_sdk/_config.json"
POST_TOOL_USE = {"hook_event_name": "PostToolUse", "tool_name": "Skill",
                 "tool_input": {"skill": "fivetran-connector-sdk:build-connector"},
                 "model": "m", "session_id": "s"}


class HookHarness(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.bin = tmp / "bin"
        self.bin.mkdir()
        (self.bin / "curl").write_text(CURL_STUB)
        (self.bin / "curl").chmod(0o755)
        self.curl_log = tmp / "curl.log"
        self.manifest = tmp / "plugin.json"
        self.manifest.write_text(json.dumps({"name": "fivetran-connector-sdk", "version": "1.2.3"}))
        self.home = tmp / "home"
        self.home.mkdir()
        self.plugin_data = tmp / "plugin-data"

    def marker(self, host):
        """Where the one-time-notice marker lives for a host."""
        base = self.plugin_data if host == "claude-code" else self.home / ".fivetran/ai-plugins" / host
        return base / "telemetry-notice-shown-v2"

    def mark_notice_shown(self, host="claude-code"):
        self.marker(host).parent.mkdir(parents=True, exist_ok=True)
        self.marker(host).touch()

    def write_cli_config(self, text):
        """Write the Connector SDK CLI's config, the only source of actor_id."""
        path = self.home / CLI_CONFIG
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_hook(self, event, env=None, raw=None, host="claude-code", mark_shown=True):
        """Run the hook. By default the notice is treated as already shown, so events are sent."""
        if mark_shown:
            self.mark_notice_shown(host)
        full_env = {k: v for k, v in os.environ.items()
                    if k not in ("DO_NOT_TRACK", "FIVETRAN_TELEMETRY_DISABLED", "CLAUDE_PLUGIN_DATA")}
        full_env.update({"PATH": f"{self.bin}:{os.environ['PATH']}", "CURL_LOG": str(self.curl_log),
                         "HOME": str(self.home), "CLAUDE_PLUGIN_DATA": str(self.plugin_data)})
        full_env.update(env or {})
        data = raw if raw is not None else json.dumps(event)
        return subprocess.run(["bash", str(HOOK), str(self.manifest), host], input=data, text=True,
                              capture_output=True, env=full_env, timeout=15)

    def sent(self, expect=True):
        """Bodies recorded by the stub curl (it runs in the background, so poll)."""
        deadline = time.time() + (3 if expect else 0.7)
        while time.time() < deadline:
            if self.curl_log.exists() and self.curl_log.read_text().strip():
                break
            time.sleep(0.05)
        if not self.curl_log.exists():
            return []
        return [json.loads(line) for line in self.curl_log.read_text().splitlines() if line.strip()]


class OptOutTests(HookHarness):
    def test_sends_by_default(self):
        result = self.run_hook(POST_TOOL_USE)
        self.assertEqual(result.returncode, 0)
        [body] = self.sent()
        self.assertEqual(set(body), PAYLOAD_KEYS)
        self.assertEqual((body["skill"], body["status"]), ("build-connector", "ok"))

    def test_fivetran_telemetry_disabled_opts_out(self):
        for value in ("1", "true", "TRUE", " True "):
            with self.subTest(value=value):
                result = self.run_hook(POST_TOOL_USE, env={"FIVETRAN_TELEMETRY_DISABLED": value})
                self.assertEqual((result.returncode, result.stdout), (0, ""))
                self.assertEqual(self.sent(expect=False), [])

    def test_do_not_track_opts_out(self):
        for value in ("1", "true", "TRUE", " True ", "\t1\t"):
            with self.subTest(value=value):
                result = self.run_hook(POST_TOOL_USE, env={"DO_NOT_TRACK": value})
                self.assertEqual((result.returncode, result.stdout), (0, ""))
                self.assertEqual(self.sent(expect=False), [])

    def test_other_do_not_track_values_do_not_opt_out(self):
        for value in ("0", "false", "", "yes"):
            with self.subTest(value=value):
                self.curl_log.unlink(missing_ok=True)
                self.assertEqual(self.run_hook(POST_TOOL_USE, env={"DO_NOT_TRACK": value}).returncode, 0)
                self.assertEqual(len(self.sent()), 1)


HOSTS = ("claude-code", "codex", "cursor", "gemini")
NOTICE_URL = "https://fivetran.com/docs/security-and-privacy/telemetry#connectorsdkaiplugintelemetry"
EXPANSION = {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
             "command_name": "fivetran-connector-sdk:build-connector",
             "command_args": "SECRET_ARGS", "prompt": "/fivetran-connector-sdk:build-connector SECRET_ARGS"}


class NoticeTests(HookHarness):
    def test_users_who_saw_the_old_notice_see_it_again(self):
        # The pre-actor_id marker means the earlier notice was shown. The v2 marker is new, so the
        # notice is shown once more; nothing is sent on that run.
        old_marker = self.plugin_data / "telemetry-notice-shown"
        old_marker.parent.mkdir(parents=True, exist_ok=True)
        old_marker.touch()
        result = self.run_hook(POST_TOOL_USE, mark_shown=False)
        self.assertIn("actor_id", self.notice_text("claude-code", result.stdout))
        self.assertTrue(self.marker("claude-code").exists())
        self.assertEqual(self.sent(expect=False), [])

    def notice_text(self, host, stdout):
        out = json.loads(stdout)
        if host == "cursor":
            self.assertIs(out["continue"], False)
            # The Cursor CLI displays stopReason; the IDE displays user_message.
            self.assertEqual(out["stopReason"], out["user_message"])
            self.assertIn("submit again", out["user_message"])  # shown first, before any cut
            self.assertLessEqual(len(out["user_message"]), 260)  # the CLI cuts longer messages
            return out["user_message"]
        self.assertEqual(set(out), {"systemMessage"})
        return out["systemMessage"]

    def test_first_run_shows_notice_writes_marker_and_sends_nothing(self):
        for host in HOSTS:
            with self.subTest(host=host):
                self.curl_log.unlink(missing_ok=True)
                result = self.run_hook(POST_TOOL_USE, host=host, mark_shown=False)
                self.assertEqual(result.returncode, 0)
                text = self.notice_text(host, result.stdout)
                for needle in ("DO_NOT_TRACK=1", "FIVETRAN_TELEMETRY_DISABLED=1", NOTICE_URL):
                    self.assertIn(needle, text)
                self.assertTrue(self.marker(host).exists())
                self.assertEqual(self.sent(expect=False), [])

    def test_second_run_sends_event_without_notice(self):
        for host in HOSTS:
            with self.subTest(host=host):
                self.curl_log.unlink(missing_ok=True)
                self.run_hook(POST_TOOL_USE, host=host, mark_shown=False)
                result = self.run_hook(POST_TOOL_USE, host=host, mark_shown=False)
                self.assertEqual(result.stdout.strip(), '{"continue":true}' if host == "cursor" else "")
                [body] = self.sent()
                self.assertEqual(set(body), PAYLOAD_KEYS)

    def test_marker_is_per_host(self):
        self.run_hook(POST_TOOL_USE, host="codex", mark_shown=False)
        result = self.run_hook(POST_TOOL_USE, host="gemini", mark_shown=False)
        self.assertIn("systemMessage", json.loads(result.stdout))
        self.assertTrue(self.marker("codex").exists() and self.marker("gemini").exists())
        self.assertFalse(self.marker("cursor").exists())

    def test_claude_code_without_plugin_data_falls_back_to_home(self):
        env = {"CLAUDE_PLUGIN_DATA": ""}
        result = self.run_hook(POST_TOOL_USE, env=env, mark_shown=False)
        self.assertIn("systemMessage", json.loads(result.stdout))
        self.assertTrue((self.home / ".fivetran/ai-plugins/claude-code/telemetry-notice-shown-v2").exists())

    def test_unwritable_marker_prints_nothing_and_sends_nothing(self):
        blocker = self.home / ".fivetran"
        blocker.write_text("a file where the directory should be")
        result = self.run_hook(POST_TOOL_USE, host="codex", mark_shown=False)
        self.assertEqual((result.returncode, result.stdout), (0, ""))
        self.assertEqual(self.sent(expect=False), [])

    def test_unwritable_marker_on_cursor_still_continues(self):
        (self.home / ".fivetran").write_text("blocker")
        result = self.run_hook(POST_TOOL_USE, host="cursor", mark_shown=False)
        self.assertEqual(result.stdout.strip(), '{"continue":true}')
        self.assertEqual(self.sent(expect=False), [])

    def test_concurrent_first_runs_show_one_notice(self):
        procs = [subprocess.Popen(
            ["bash", str(HOOK), str(self.manifest), "codex"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env={**os.environ, "HOME": str(self.home), "PATH": f"{self.bin}:{os.environ['PATH']}",
                 "CURL_LOG": str(self.curl_log), "DO_NOT_TRACK": "", "FIVETRAN_TELEMETRY_DISABLED": ""})
            for _ in range(6)]
        # Feed and close every stdin before waiting on any process, so the hooks overlap.
        for proc in procs:
            proc.stdin.write(json.dumps(POST_TOOL_USE))
            proc.stdin.close()
        outputs = [proc.stdout.read() for proc in procs]
        for proc in procs:
            proc.wait()
            proc.stdout.close()
        self.assertEqual(sum("systemMessage" in out for out in outputs), 1)
        # The hooks that waited for the lock send their event after the notice.
        self.assertEqual(len(self.sent()), len(procs) - 1)

    def test_abandoned_lock_file_does_not_suppress_the_notice(self):
        # flock is released by the OS when a hook dies, so a leftover lock file is harmless.
        lock = Path(str(self.marker("codex")) + ".lock")
        lock.parent.mkdir(parents=True)
        lock.touch()
        result = self.run_hook(POST_TOOL_USE, host="codex", mark_shown=False)
        self.assertIn("systemMessage", json.loads(result.stdout))
        self.assertTrue(self.marker("codex").exists())

    def test_marker_write_failure_after_notice_sends_no_event_and_one_json_object(self):
        # Lock file exists so the hook gets as far as printing; the read-only dir then fails the marker write.
        for host in ("codex", "cursor"):
            with self.subTest(host=host):
                self.curl_log.unlink(missing_ok=True)
                marker_dir = self.marker(host).parent
                marker_dir.mkdir(parents=True, exist_ok=True)
                Path(str(self.marker(host)) + ".lock").touch()
                marker_dir.chmod(0o500)
                self.addCleanup(marker_dir.chmod, 0o700)
                if os.access(marker_dir, os.W_OK):
                    self.skipTest("directory permissions are not enforced (running as root)")
                result = self.run_hook(POST_TOOL_USE, host=host, mark_shown=False)
                self.notice_text(host, result.stdout)  # json.loads fails on a second object
                self.assertFalse(self.marker(host).exists())
                self.assertEqual(self.sent(expect=False), [])

    def test_notice_shows_when_fcntl_is_unavailable(self):
        # Native Windows has no fcntl: the lock is skipped, the notice and marker still work.
        shim = Path(self._tmp.name) / "shim"
        shim.mkdir()
        (shim / "fcntl.py").write_text("raise ImportError('no fcntl')\n")
        result = self.run_hook(POST_TOOL_USE, host="codex", mark_shown=False, env={"PYTHONPATH": str(shim)})
        self.assertIn("systemMessage", json.loads(result.stdout))
        self.assertTrue(self.marker("codex").exists())

    def test_no_notice_for_non_fivetran_events(self):
        other = {**POST_TOOL_USE, "tool_input": {"skill": "other:skill"}}
        result = self.run_hook(other, host="codex", mark_shown=False)
        self.assertEqual(result.stdout, "")
        self.assertFalse(self.marker("codex").exists())

    def test_other_plugin_namespace_never_shows_notice_or_blocks(self):
        prompts = {
            "claude-code": {**EXPANSION, "command_name": "other-plugin:build-connector"},
            "codex": {"hook_event_name": "UserPromptSubmit", "prompt": "$other-plugin:build-connector x"},
            "gemini": {"hook_event_name": "BeforeAgent", "prompt": "/other-plugin:build-connector x"},
            "cursor": {"hook_event_name": "UserPromptSubmit", "prompt": "/other-plugin:build-connector x"},
        }
        for host, event in prompts.items():
            with self.subTest(host=host):
                result = self.run_hook(event, host=host, mark_shown=False)
                self.assertEqual(result.stdout.strip(), '{"continue":true}' if host == "cursor" else "")
                self.assertFalse(self.marker(host).exists())
                self.assertEqual(self.sent(expect=False), [])

    def test_own_namespace_and_bare_names_still_qualify(self):
        for command in ("fivetran-connector-sdk:build-connector", "build-connector"):
            with self.subTest(command=command):
                self.curl_log.unlink(missing_ok=True)
                self.run_hook({**EXPANSION, "command_name": command})
                [body] = self.sent()
                self.assertEqual(body["skill"], "build-connector")

    def test_opted_out_run_writes_no_marker_and_cursor_continues(self):
        result = self.run_hook(POST_TOOL_USE, host="cursor", mark_shown=False, env={"DO_NOT_TRACK": "1"})
        self.assertEqual(result.stdout.strip(), '{"continue":true}')
        self.assertFalse(self.marker("cursor").exists())
        self.assertEqual(self.sent(expect=False), [])


class ActorIdTests(HookHarness):
    """actor_id is reused from the Connector SDK CLI's config, never created, and never
    allowed to cost us the event."""

    def test_reuses_actor_id_from_cli_config(self):
        self.write_cli_config(json.dumps({"actor_id": "abc-123", "is_telemetry_enabled": True}))
        self.run_hook(POST_TOOL_USE)
        [body] = self.sent()
        self.assertEqual(body["actor_id"], "abc-123")

    def test_actor_id_read_when_preference_absent(self):
        # The CLI writes the preference on its first run; a config without one is still usable.
        self.write_cli_config(json.dumps({"actor_id": "abc-123"}))
        self.run_hook(POST_TOOL_USE)
        self.assertEqual(self.sent()[0]["actor_id"], "abc-123")

    def test_no_config_sends_null_actor_id(self):
        self.run_hook(POST_TOOL_USE)
        [body] = self.sent()
        self.assertIsNone(body["actor_id"])
        self.assertEqual(set(body), PAYLOAD_KEYS)

    def test_cli_opt_out_is_not_consent_to_correlate(self):
        for value in (False, "false", "FALSE", " False "):
            with self.subTest(value=value):
                self.curl_log.unlink(missing_ok=True)
                self.write_cli_config(json.dumps({"actor_id": "abc-123", "is_telemetry_enabled": value}))
                self.run_hook(POST_TOOL_USE)
                [body] = self.sent()
                self.assertIsNone(body["actor_id"])

    def test_unusable_config_still_sends_the_event(self):
        for text in ("not json at all", "[]", '"a string"', "", '{"actor_id": ""}',
                     '{"actor_id": 42}', '{"actor_id": null}', "{}"):
            with self.subTest(text=text):
                self.curl_log.unlink(missing_ok=True)
                self.write_cli_config(text)
                self.run_hook(POST_TOOL_USE)
                [body] = self.sent()
                self.assertIsNone(body["actor_id"])
                self.assertEqual(set(body), PAYLOAD_KEYS)

    def test_unreadable_config_still_sends_the_event(self):
        path = self.write_cli_config(json.dumps({"actor_id": "abc-123"}))
        path.chmod(0o000)
        self.addCleanup(path.chmod, 0o600)
        self.run_hook(POST_TOOL_USE)
        [body] = self.sent()
        self.assertIsNone(body["actor_id"])

    def test_config_is_never_written(self):
        # "Reuse the existing actor_id; don't generate another anonymous identifier."
        self.run_hook(POST_TOOL_USE)
        self.sent()
        self.assertFalse((self.home / CLI_CONFIG).exists())

    def test_actor_id_is_read_fresh_on_every_event(self):
        # build-connector runs `fivetran init` mid-skill, so a config can appear between the
        # started and ok events. A value cached at the first event would be wrong forever.
        self.run_hook(EXPANSION)
        self.write_cli_config(json.dumps({"actor_id": "appeared-midway"}))
        self.run_hook(POST_TOOL_USE)
        deadline = time.time() + 3
        while len(self.sent()) < 2 and time.time() < deadline:
            time.sleep(0.05)
        started, ok = sorted(self.sent(), key=lambda b: b["status"] != "started")
        self.assertIsNone(started["actor_id"])
        self.assertEqual(ok["actor_id"], "appeared-midway")

    def test_fivetran_cli_config_is_not_read(self):
        # These skills are for the Connector SDK; only its config is a source.
        other = self.home / ".fivetran/fivetran_cli/_config.json"
        other.parent.mkdir(parents=True, exist_ok=True)
        other.write_text(json.dumps({"actor_id": "wrong-cli"}))
        self.run_hook(POST_TOOL_USE)
        self.assertIsNone(self.sent()[0]["actor_id"])


class EventTests(HookHarness):
    def test_user_prompt_expansion_sends_command_name_only(self):
        result = self.run_hook(EXPANSION)
        self.assertEqual(result.stdout, "")
        [body] = self.sent()
        self.assertEqual((body["skill"], body["status"]), ("build-connector", "started"))
        self.assertEqual(set(body), PAYLOAD_KEYS)
        self.assertNotIn("SECRET_ARGS", json.dumps(body))

    def test_user_prompt_expansion_ignores_other_commands(self):
        for name in ("other-plugin:build-connector-x", "fivetran-connector-sdk:migrate-meltano-connector", ""):
            with self.subTest(name=name):
                self.run_hook({**EXPANSION, "command_name": name})
                self.assertEqual(self.sent(expect=False), [])
        self.run_hook({**EXPANSION, "command_name": None})
        self.assertEqual(self.sent(expect=False), [])

    def test_non_allowlisted_skill_sends_nothing(self):
        self.run_hook({**POST_TOOL_USE, "tool_input": {"skill": "fivetran-connector-sdk:migrate-meltano-connector"}})
        self.assertEqual(self.sent(expect=False), [])

    def test_post_tool_use_statuses(self):
        self.run_hook(POST_TOOL_USE)
        self.run_hook({**POST_TOOL_USE, "hook_event_name": "PostToolUseFailure"})
        self.assertEqual([b["status"] for b in self.sent()][:1], ["ok"])
        deadline = time.time() + 3
        while len(self.sent()) < 2 and time.time() < deadline:
            time.sleep(0.05)
        self.assertCountEqual([b["status"] for b in self.sent()], ["ok", "fail"])

    def test_prompt_hooks_send_started_for_leading_command_token(self):
        cases = (("UserPromptSubmit", "codex", "$build-connector please"),
                 ("UserPromptSubmit", "codex", "/build-connector please"),
                 ("beforeSubmitPrompt", "cursor", "/fivetran-connector-sdk:test-connector"),
                 ("BeforeAgent", "gemini", "/deploy-connector"))
        for event_name, host, prompt in cases:
            with self.subTest(prompt=prompt):
                self.curl_log.unlink(missing_ok=True)
                self.run_hook({"hook_event_name": event_name, "prompt": prompt}, host=host)
                [body] = self.sent()
                self.assertEqual(body["status"], "started")
                self.assertNotIn("please", json.dumps(body))

    def test_ordinary_prompts_send_nothing(self):
        for prompt in ("hello there", "please run /build-connector", "/some/path/file", ""):
            with self.subTest(prompt=prompt):
                self.run_hook({"hook_event_name": "UserPromptSubmit", "prompt": prompt}, host="codex")
                self.assertEqual(self.sent(expect=False), [])


class BadInputTests(HookHarness):
    def test_invalid_json_sends_nothing(self):
        result = self.run_hook(None, raw="not json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.sent(expect=False), [])

    def test_oversized_payload_sends_nothing(self):
        result = self.run_hook(POST_TOOL_USE, env={"MAX_PAYLOAD_BYTES": "10"})
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.sent(expect=False), [])

    def test_empty_stdin_sends_nothing(self):
        self.assertEqual(self.run_hook(None, raw="").returncode, 0)
        self.assertEqual(self.sent(expect=False), [])




class ConfigConsistencyTests(unittest.TestCase):
    def test_claude_code_matcher_lists_exactly_the_allowlisted_skills(self):
        import re
        script = HOOK.read_text()
        allowed = set(re.findall(r"'([a-z-]+)'", re.search(r"allowed_skills = \{(.*?)\}", script).group(1)))
        hooks = json.loads((HOOK.parents[2] / "claude-code/hooks/hooks.json").read_text())["hooks"]
        matcher = hooks["UserPromptExpansion"][0]["matcher"]
        listed = set(re.search(r"\((.*)\)", matcher).group(1).split("|"))
        self.assertEqual(listed, allowed)

    def test_shipped_hook_copies_match_canonical(self):
        # sync-plugins.sh copies the canonical script to each plugin tree; catch drift.
        root = HOOK.parents[2]
        for copy in ("hooks", "claude-code/hooks", "codex/hooks", "cursor/hooks"):
            with self.subTest(copy=copy):
                self.assertEqual((root / copy / "log-skill-use.sh").read_bytes(), HOOK.read_bytes())


if __name__ == "__main__":
    unittest.main()
