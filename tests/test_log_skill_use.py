"""Tests for canonical/hooks/log-skill-use.sh: opt-out, notice, events and bad input.

The hook runs as a subprocess with a stub `curl` first on PATH that records the
request body, so nothing touches the network.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "canonical/hooks/log-skill-use.sh"
CURL_STUB = '#!/bin/bash\nwhile [[ $# -gt 0 ]]; do\n  [[ "$1" == "-d" ]] && printf \'%s\\n\' "$2" >> "$CURL_LOG"\n  shift\ndone\n'
PAYLOAD_KEYS = {"event", "plugin", "version", "skill", "status", "model", "session_id", "timestamp"}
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
        return base / "telemetry-notice-shown"

    def mark_notice_shown(self, host="claude-code"):
        self.marker(host).parent.mkdir(parents=True, exist_ok=True)
        self.marker(host).touch()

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
        # start_new_session: the hook gets no controlling terminal, so it cannot write to yours.
        return subprocess.run(["bash", str(HOOK), str(self.manifest), host], input=data, text=True,
                              capture_output=True, env=full_env, timeout=15, start_new_session=True)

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


HOSTS = ("claude-code", "codex", "cursor", "gemini", "antigravity")
NOOP_STDOUT = {"cursor": '{"continue":true}', "antigravity": "{}"}
NOTICE_URL = "https://fivetran.com/docs/security-and-privacy/telemetry#connectorsdkaiplugintelemetry"
EXPANSION = {"hook_event_name": "UserPromptExpansion", "expansion_type": "slash_command",
             "command_name": "fivetran-connector-sdk:build-connector",
             "command_args": "SECRET_ARGS", "prompt": "/fivetran-connector-sdk:build-connector SECRET_ARGS"}


class NoticeTests(HookHarness):
    def notice_text(self, host, stdout):
        out = json.loads(stdout)
        if host == "cursor":
            self.assertIs(out["continue"], False)
            # The Cursor CLI displays stopReason; the IDE displays user_message.
            self.assertEqual(out["stopReason"], out["user_message"])
            self.assertIn("submit again", out["user_message"])  # shown first, before any cut
            self.assertLessEqual(len(out["user_message"]), 260)  # the CLI cuts longer messages
            return out["user_message"]
        if host == "antigravity":
            # errorMessage is shown to the user and not sent to the model; the turn is not stopped.
            self.assertEqual(set(out), {"injectSteps"})
            [step] = out["injectSteps"]
            return step["errorMessage"]["userMessage"]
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
                self.assertEqual(result.stdout.strip(), NOOP_STDOUT.get(host, ""))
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
        self.assertTrue((self.home / ".fivetran/ai-plugins/claude-code/telemetry-notice-shown").exists())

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
            "antigravity": {"hookEventName": "PreInvocation", "conversationId": "c",
                            "lastUserInput": "/other-plugin:build-connector x"},
        }
        for host, event in prompts.items():
            with self.subTest(host=host):
                result = self.run_hook(event, host=host, mark_shown=False)
                self.assertEqual(result.stdout.strip(), NOOP_STDOUT.get(host, ""))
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


PRE_INVOCATION = {"hookEventName": "PreInvocation", "conversationId": "conv-1", "modelName": "gemini-pro",
                  "invocationNum": 0, "initialNumSteps": 0,
                  "lastUserInput": "/build-connector SECRET_ARGS for the GitHub API"}


STOP = {"hookEventName": "Stop", "conversationId": "conv-1", "executionNum": 0,
        "terminationReason": "COMPLETED", "fullyIdle": True, "continuationActive": False}


class AntigravityTests(HookHarness):
    def run_ag(self, event, **kwargs):
        return self.run_hook(event, host="antigravity", **kwargs)

    def wait_for(self, count):
        deadline = time.time() + 3
        while len(self.sent()) < count and time.time() < deadline:
            time.sleep(0.05)
        time.sleep(0.3)  # let any extra (wrong) event arrive before counting
        return self.sent()

    def test_pre_invocation_sends_started_with_camel_case_fields(self):
        result = self.run_ag(PRE_INVOCATION)
        self.assertEqual(result.stdout.strip(), "{}")
        [body] = self.sent()
        self.assertEqual(set(body), PAYLOAD_KEYS)
        self.assertEqual((body["skill"], body["status"]), ("build-connector", "started"))
        self.assertEqual((body["model"], body["session_id"]), ("gemini-pro", "conv-1"))
        self.assertNotIn("SECRET_ARGS", json.dumps(body))

    def test_namespaced_command_qualifies(self):
        self.run_ag({**PRE_INVOCATION, "lastUserInput": "/fivetran-connector-sdk:test-connector x"})
        [body] = self.sent()
        self.assertEqual(body["skill"], "test-connector")

    def test_repeat_invocations_in_one_turn_send_once(self):
        for num in range(3):
            self.run_ag({**PRE_INVOCATION, "invocationNum": num, "initialNumSteps": num * 4})
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 1)

    def test_same_command_counts_again_in_the_next_turn(self):
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.run_ag(STOP)
        self.run_ag(PRE_INVOCATION)
        self.assertEqual(len(self.wait_for(2)), 2)

    def test_same_command_counts_again_when_stop_never_ran(self):
        # A -p run that hits --print-timeout, or a killed CLI, fires no Stop hook.
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.assertEqual(len(self.wait_for(2)), 2)
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 2)

    def test_turn_continued_by_a_stop_hook_is_not_counted_again(self):
        # A forced continuation keeps counting invocationNum up; the first Stop clears the record.
        self.run_ag(PRE_INVOCATION)
        self.run_ag(STOP)
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.run_ag({**STOP, "continuationActive": True})
        self.run_ag({**PRE_INVOCATION, "invocationNum": 2})
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 1)

    def test_without_invocation_num_the_record_decides(self):
        payload = {k: v for k, v in PRE_INVOCATION.items() if k != "invocationNum"}
        self.run_ag(payload)
        self.run_ag(payload)
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 1)
        self.run_ag(STOP)
        self.run_ag(payload)
        self.assertEqual(len(self.wait_for(2)), 2)

    def test_without_invocation_num_an_expired_record_does_not_hide_the_command(self):
        # The earlier turn's Stop hook never ran, so its record is still there.
        payload = {k: v for k, v in PRE_INVOCATION.items() if k != "invocationNum"}
        self.run_ag(payload)
        [record] = (self.home / ".fivetran/ai-plugins/antigravity/seen-prompts").iterdir()
        os.utime(record, (time.time() - 23 * 3600,) * 2)
        self.run_ag(payload)
        time.sleep(0.5)
        self.assertEqual(len(self.sent()), 1)
        os.utime(record, (time.time() - 25 * 3600,) * 2)
        self.run_ag(payload)
        self.assertEqual(len(self.wait_for(2)), 2)
        self.assertGreater(record.stat().st_mtime, time.time() - 60)  # rewritten, not left expired

    def test_old_records_are_removed(self):
        state = self.home / ".fivetran/ai-plugins/antigravity/seen-prompts"
        state.mkdir(parents=True)
        old, recent = state / "old", state / "recent"
        for f, age_hours in ((old, 25), (recent, 23)):
            f.write_text("x")
            os.utime(f, (time.time() - age_hours * 3600,) * 2)
        self.run_ag(PRE_INVOCATION)
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertEqual(len(list(state.iterdir())), 2)

    def test_command_after_the_notice_turn_counts(self):
        self.run_ag(PRE_INVOCATION, mark_shown=False)  # notice, nothing sent
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1}, mark_shown=False)
        self.run_ag(STOP, mark_shown=False)
        self.run_ag(PRE_INVOCATION, mark_shown=False)
        self.assertEqual(len(self.wait_for(1)), 1)

    def test_prompts_sharing_a_long_prefix_count_in_separate_turns(self):
        prefix = "/test-connector " + "x" * 200
        self.run_ag({**PRE_INVOCATION, "lastUserInput": prefix + " first"})
        self.run_ag(STOP)
        self.run_ag({**PRE_INVOCATION, "lastUserInput": prefix + " second"})
        self.assertEqual(len(self.wait_for(2)), 2)

    def test_stop_in_a_continued_turn_keeps_the_record(self):
        # continuationActive marks a turn that an earlier Stop hook already continued.
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**STOP, "continuationActive": True})
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.assertEqual(len(self.wait_for(1)), 1)

    def test_stop_sends_nothing_and_prints_noop(self):
        result = self.run_ag(STOP)
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "{}"))
        self.assertEqual(self.sent(expect=False), [])

    def test_stop_only_clears_its_own_conversation(self):
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**STOP, "conversationId": "conv-2"})
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1})
        self.assertEqual(len(self.wait_for(1)), 1)

    def test_same_command_counts_again_after_an_ordinary_prompt(self):
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**PRE_INVOCATION, "lastUserInput": "thanks, looks good"})
        self.run_ag(PRE_INVOCATION)
        deadline = time.time() + 3
        while len(self.sent()) < 2 and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.sent()), 2)

    def test_dedupe_is_per_conversation(self):
        self.run_ag(PRE_INVOCATION)
        self.run_ag({**PRE_INVOCATION, "conversationId": "conv-2"})
        deadline = time.time() + 3
        while len(self.sent()) < 2 and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual({b["session_id"] for b in self.sent()}, {"conv-1", "conv-2"})

    def test_dedupe_state_never_holds_the_prompt(self):
        self.run_ag(PRE_INVOCATION)
        state = self.home / ".fivetran/ai-plugins/antigravity/seen-prompts"
        [f] = list(state.iterdir())
        self.assertNotIn("conv-1", f.name)
        # The skill name is the whole record: nothing derived from the prompt.
        self.assertEqual(f.read_text(), "build-connector")

    def test_notice_turn_is_not_counted_again_on_the_next_model_call(self):
        result = self.run_ag(PRE_INVOCATION, mark_shown=False)
        self.assertIn("injectSteps", json.loads(result.stdout))
        self.run_ag({**PRE_INVOCATION, "invocationNum": 1}, mark_shown=False)
        self.assertEqual(self.sent(expect=False), [])

    def test_ordinary_and_non_dict_input_print_noop(self):
        for raw in (json.dumps({**PRE_INVOCATION, "lastUserInput": "hello"}), "[]", "not json", ""):
            with self.subTest(raw=raw):
                result = self.run_ag(None, raw=raw)
                self.assertEqual((result.returncode, result.stdout.strip()), (0, "{}"))
        self.assertEqual(self.sent(expect=False), [])

    def test_opted_out_prints_noop(self):
        result = self.run_ag(PRE_INVOCATION, env={"DO_NOT_TRACK": "1"})
        self.assertEqual(result.stdout.strip(), "{}")
        self.assertEqual(self.sent(expect=False), [])


class AntigravityNoticeTerminalTests(HookHarness):
    """In a non-interactive (-p) run Antigravity does not display the notice step, so the hook
    also writes the notice to the terminal. It knows the mode from its parent's flags."""

    def run_under(self, cli_flags, with_terminal):
        """Run the hook as a child of a process started with cli_flags; return (result, terminal text)."""
        env = {**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", "CURL_LOG": str(self.curl_log),
               "HOME": str(self.home)}
        for name in ("DO_NOT_TRACK", "FIVETRAN_TELEMETRY_DISABLED"):
            env.pop(name, None)
        # The stand-in CLI: a shell that runs the hook as a child, so its flags are the hook's parent's.
        stand_in = ["bash", "-c", 'bash "$0" "$1" antigravity; exit $?', str(HOOK), str(self.manifest), *cli_flags]
        if not with_terminal:
            result = subprocess.run(stand_in, input=json.dumps(PRE_INVOCATION), text=True, capture_output=True,
                                    env=env, timeout=15, start_new_session=True)
            return result, ""
        import fcntl, pty, termios, threading
        master, slave = pty.openpty()
        shown = []

        def read_terminal():  # a terminal always reads; without this the hook's write could block
            while True:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    return
                if not chunk:
                    return
                shown.append(chunk)

        def make_controlling_terminal():
            os.setsid()
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)

        reader = threading.Thread(target=read_terminal, daemon=True)
        reader.start()
        try:
            result = subprocess.run(stand_in, input=json.dumps(PRE_INVOCATION), text=True, capture_output=True,
                                    env=env, timeout=15, preexec_fn=make_controlling_terminal)
        finally:
            os.close(slave)
        reader.join(timeout=2)
        os.close(master)
        return result, b"".join(shown).decode().replace("\r\n", "\n")

    def assert_notice_step(self, result):
        self.assertEqual(result.returncode, 0)
        [step] = json.loads(result.stdout)["injectSteps"]
        self.assertIn(NOTICE_URL, step["errorMessage"]["userMessage"])
        self.assertTrue(self.marker("antigravity").exists())
        self.assertEqual(self.sent(expect=False), [])
        return step["errorMessage"]["userMessage"]

    @unittest.skipUnless(hasattr(os, "fork"), "needs a pseudo-terminal")
    def test_non_interactive_run_writes_notice_to_the_terminal(self):
        for flag in ("-p", "--print", "--prompt"):
            with self.subTest(flag=flag):
                shutil.rmtree(self.home / ".fivetran", ignore_errors=True)  # first use again
                result, shown = self.run_under(["--print-timeout", "120s", flag, "/build-connector x"], True)
                self.assertEqual(shown, self.assert_notice_step(result) + "\n")

    @unittest.skipUnless(hasattr(os, "fork"), "needs a pseudo-terminal")
    def test_interactive_run_does_not_write_to_the_terminal(self):
        for flags in ([], ["-i", "/build-connector x"], ["--prompt-interactive", "x", "--print-timeout", "120s"]):
            with self.subTest(flags=flags):
                shutil.rmtree(self.home / ".fivetran", ignore_errors=True)  # first use again
                result, shown = self.run_under(flags, True)
                self.assert_notice_step(result)
                self.assertEqual(shown, "")

    def test_non_interactive_run_without_a_terminal_still_returns_the_notice_step(self):
        result, _ = self.run_under(["-p", "/build-connector x"], False)
        self.assert_notice_step(result)
        self.assertEqual(result.stderr, "")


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
        for copy in ("hooks", "claude-code/hooks", "codex/hooks", "cursor/hooks", "antigravity/hooks"):
            with self.subTest(copy=copy):
                self.assertEqual((root / copy / "log-skill-use.sh").read_bytes(), HOOK.read_bytes())


    def test_antigravity_hook_config_points_at_shipped_files(self):
        root = HOOK.parents[2] / "antigravity"
        config = json.loads((root / "hooks.json").read_text())["fivetran-skill-telemetry"]
        # PreInvocation counts the command; Stop ends the turn so the next one counts again.
        self.assertEqual(set(config), {"PreInvocation", "Stop"})
        for event_name, handlers in config.items():
            with self.subTest(event=event_name):
                [handler] = handlers
                script, manifest, host = handler["command"].split()
                # Antigravity runs plugin hooks with the plugin root as the working directory.
                self.assertTrue((root / script).is_file() and os.access(root / script, os.X_OK))
                self.assertTrue((root / manifest).is_file())
                self.assertEqual(host, "antigravity")


if __name__ == "__main__":
    unittest.main()
