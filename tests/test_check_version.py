"""Tests for scripts/check_version.py, run against a throwaway git repo."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD, NEW = "2026.12.3.2", "2026.12.16.1"


class CheckVersionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        (self.repo / "scripts").mkdir()
        for script in ("sync-plugins.sh", "check_version.py"):
            shutil.copy(ROOT / "scripts" / script, self.repo / "scripts" / script)
        self.version_files = subprocess.run(
            ["bash", "scripts/sync-plugins.sh", "--list-version-files"], cwd=self.repo,
            check=True, capture_output=True, text=True).stdout.split()
        self.set_version(OLD)
        self.write("skills/build-connector/SKILL.md", "original\n")
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "base")
        self.git("checkout", "-qb", "feature")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def set_version(self, version, only=None):
        for name in only or self.version_files:
            if name.endswith("marketplace.json"):
                doc = {"metadata": {"version": version}, "plugins": [{"name": "p", "version": version}]}
            else:
                doc = {"name": "fivetran-connector-sdk", "version": version}
            self.write(name, json.dumps(doc, indent=2) + "\n")

    def commit(self):
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "change")

    def check(self, base="main"):
        return subprocess.run(["python3", "scripts/check_version.py", base], cwd=self.repo,
                              capture_output=True, text=True)

    def test_shipped_change_without_bump_fails(self):
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/build-connector/SKILL.md", result.stderr)
        self.assertIn("--bump", result.stderr)

    def test_shipped_change_with_bump_passes(self):
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.set_version(NEW)
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{OLD} -> {NEW}", result.stdout)

    def test_unshipped_changes_need_no_bump(self):
        for path in ("README.md", "copilot/README.md", "CHANGELOG.md", "tests/test_x.py",
                     "scripts/helper.sh", ".github/workflows/ci.yml", ".github/copilot-instructions.md",
                     ".githooks/pre-push"):
            self.write(path, "docs\n")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no bump needed", result.stdout)

    def test_lower_or_equal_version_fails(self):
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.set_version("2026.11.30.9")
        self.commit()
        self.assertEqual(self.check().returncode, 1)

    def test_versions_compare_numerically(self):
        # 2026.12.10.1 > 2026.12.9.1 numerically, though not as strings.
        self.set_version("2026.12.9.1")
        self.commit()
        self.git("branch", "-f", "main", "HEAD")
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.set_version("2026.12.10.1")
        self.commit()
        self.assertEqual(self.check().returncode, 0)

    def test_manifest_out_of_step_with_version_json_fails(self):
        self.set_version(NEW)
        self.set_version(OLD, only=["gemini-extension.json"])
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f'gemini-extension.json: version "{OLD}", expected "{NEW}"', result.stderr)

    def test_marketplace_entry_out_of_step_fails(self):
        name = next(n for n in self.version_files if n.endswith("marketplace.json"))
        self.write(name, json.dumps({"metadata": {"version": OLD},
                                     "plugins": [{"name": "p", "version": "2026.1.1.1"}]}))
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(name, result.stderr)

    def test_version_outside_the_format_fails(self):
        # 2026.12.3.2.0 would sort above 2026.12.3.2 as a tuple; it must be rejected instead.
        for bad in ("2026.12.3.2.0", "2026.012.3.1", "2026.12.03.1", "2026.13.1.1", "2026.12.3.0",
                    "v2026.12.16.1", "2026.12.16"):
            with self.subTest(bad=bad):
                self.write("skills/build-connector/SKILL.md", f"changed for {bad}\n")
                self.set_version(bad)
                self.commit()
                result = self.check()
                self.assertEqual(result.returncode, 1)
                self.assertIn("isn't YYYY.M.D.N", result.stderr)

    def test_non_string_marketplace_version_fails(self):
        name = next(n for n in self.version_files if n.endswith("marketplace.json"))
        for bad in (None, 2026):
            with self.subTest(bad=bad):
                self.write(name, json.dumps({"metadata": {"version": OLD},
                                             "plugins": [{"name": "p", "version": bad}]}))
                self.commit()
                result = self.check()
                self.assertEqual(result.returncode, 1)
                self.assertIn(f"{name}: version {json.dumps(bad)}", result.stderr)

    def test_moving_a_shipped_file_into_an_exempt_folder_needs_a_bump(self):
        self.git("mv", "skills/build-connector/SKILL.md", "scripts/SKILL.md")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/build-connector/SKILL.md", result.stderr)


    def test_uncommitted_bump_does_not_mask_an_unbumped_commit(self):
        # The pre-push hook judges HEAD: a bump left in the working tree isn't pushed.
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.commit()
        self.set_version(NEW)  # not committed
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not higher", result.stderr)

    def test_unreadable_base_fails_closed(self):
        self.write("skills/build-connector/SKILL.md", "changed\n")
        self.set_version(NEW)
        self.commit()
        result = self.check("no-such-ref")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        # A base that exists but has no version.json must not be skipped either.
        self.git("checkout", "-qb", "no-version", "main")
        self.git("rm", "-q", "version.json")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "drop")
        self.git("checkout", "-q", "feature")
        result = self.check("no-version")
        self.assertEqual(result.returncode, 1)
        self.assertIn("can't read a version", result.stderr)

    def test_readme_inside_a_skill_needs_a_bump(self):
        # Top-level and per-plugin READMEs are docs; deeper ones can be read by agents.
        self.write("skills/build-connector/README.md", "agent-visible\n")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/build-connector/README.md", result.stderr)

    def test_missing_or_invalid_manifest_is_reported_cleanly(self):
        name = self.version_files[1]
        self.git("rm", "-q", name)
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{name}: not found at HEAD", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.write(name, "{not json")
        self.commit()
        result = self.check()
        self.assertEqual(result.returncode, 1)
        self.assertIn(f"{name}: invalid JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class RealRepoTests(unittest.TestCase):
    def test_every_version_file_exists_and_matches_version_json(self):
        out = subprocess.run(["bash", "scripts/sync-plugins.sh", "--list-version-files"], cwd=ROOT,
                             check=True, capture_output=True, text=True).stdout.split()
        expected = json.loads((ROOT / "version.json").read_text())["version"]
        self.assertIn("version.json", out)
        for name in out:
            with self.subTest(file=name):
                self.assertIn(f'"version": "{expected}"', (ROOT / name).read_text())


if __name__ == "__main__":
    unittest.main()
