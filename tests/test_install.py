import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import hashlib
import importlib.util
import json

INSTALL = Path(__file__).resolve().parents[1] / "install.py"

class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / ".claude"
        self.home.mkdir()
    def tearDown(self):
        self.temp.cleanup()
    def run_install(self, *args, env=None):
        return subprocess.run([sys.executable, str(INSTALL), "--claude-dir", str(self.home), *args], capture_output=True, text=True, env=env)
    def test_previous_release_upgrades(self):
        import runpy
        known = runpy.run_path(str(INSTALL))['KNOWN_HASHES']['skills/opus-team/SKILL.md']
        self.assertIn('0d5dee482aacd156523f2fb47e7049ec508007a9feed699e8927fc3f0d665a3f',known)
        self.assertIn('02879a5ca96d8cb8b3e4b1f7efc66b6611e841eab66b9f01cf38fc926661225b',known)

    def test_every_checked_file_is_installed(self):
        self.assertEqual(self.run_install().returncode, 0)
        for name in ("skills/opus-team/COORDINATION.md", "skills/opus-team/board.py"):
            self.assertTrue((self.home/name).is_file(), name)

    def test_full_workflow_installed(self):
        self.assertEqual(self.run_install("--keep-model").returncode,0)
        skill = self.home/"skills/opus-team"
        for name in ("research.py","team.py","loop.py","suite.py","guard.py","roster.py","gate.py"):
            self.assertTrue((skill/name).is_file(),name)
        self.assertIn("division=research",(skill/"SKILL.md").read_text())
        (skill/"research.py").write_text("custom")
        self.assertNotEqual(self.run_install("--keep-model").returncode,0)
        self.assertEqual((skill/"research.py").read_text(),"custom")

    def test_dry_run(self):
        self.assertEqual(self.run_install("--dry-run").returncode, 0)
        self.assertEqual(list(self.home.iterdir()), [])
    def test_preserve_and_repeat(self):
        settings = self.home / "settings.json"
        guide = self.home / "CLAUDE.md"
        settings.write_text(json.dumps({"model":"sonnet", "hooks":{"FileChanged":[]}, "permissions":{"deny":["Bash(rm *)"]}}))
        guide.write_text("Existing guidance\n")
        self.assertEqual(self.run_install().returncode, 0)
        config = json.loads(settings.read_text())
        self.assertEqual(config["model"], "opus")
        self.assertEqual(config["hooks"], {"FileChanged":[]})
        self.assertEqual(config["permissions"], {"deny":["Bash(rm *)"]})
        self.assertTrue(guide.read_text().startswith("Existing guidance\n"))
        self.assertEqual(len(list((self.home/"agents").glob("*.md"))), 3)
        self.assertTrue((self.home/"skills/opus-team/SKILL.md").exists())
        self.assertIn("already installed", self.run_install().stdout)
        self.assertEqual(guide.read_text().count("<!-- opus-team:begin -->"), 1)
        backup = next((self.home/"opus-team-backups").iterdir())
        self.assertEqual(json.loads((backup/"settings.json").read_text())["model"], "sonnet")
    def test_keep_model(self):
        settings = self.home / "settings.json"
        settings.write_text('{"model":"haiku"}')
        self.assertEqual(self.run_install("--keep-model").returncode, 0)
        self.assertEqual(json.loads(settings.read_text())["model"], "haiku")
    def test_conflict_no_install(self):
        agents = self.home/"agents"
        agents.mkdir()
        (agents/"opus-team-haiku.md").write_text("different")
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertFalse((self.home/"skills").exists())
        self.assertFalse((self.home/"CLAUDE.md").exists())
    def test_malformed_settings_no_install(self):
        (self.home/"settings.json").write_text("invalid json")
        self.assertNotEqual(self.run_install().returncode, 0)
        self.assertFalse((self.home/"skills").exists())

    def test_upgrade_and_custom_edit(self):
        self.assertEqual(self.run_install().returncode,0)
        skill=self.home/"skills/opus-team/SKILL.md"
        manifest=self.home/"opus-team-manifest.json"
        rec=json.loads(manifest.read_text())
        old=b"previous managed version"
        skill.write_bytes(old)
        rec["files"]["skills/opus-team/SKILL.md"]=hashlib.sha256(old).hexdigest()
        manifest.write_text(json.dumps(rec))
        self.assertEqual(self.run_install().returncode,0)
        self.assertEqual(skill.read_bytes(),(INSTALL.parent/"skills/opus-team/SKILL.md").read_bytes())
        skill.write_bytes(b"locally customized version")
        self.assertNotEqual(self.run_install().returncode,0)
        self.assertEqual(skill.read_bytes(),b"locally customized version")

    def test_rollback_late_write_failure(self):
        path=INSTALL.parent/"install.py"
        spec=importlib.util.spec_from_file_location("team_installer_opus_team",path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        original=self.home/"original.txt"
        added=self.home/"added.txt"
        failing=self.home/"failing.txt"
        original.write_bytes(b"old")
        real_write=module.atomic_write
        def fail_only_last(p,data,mode):
            if p==failing:
                raise OSError("simulated failure")
            return real_write(p,data,mode)
        with patch.object(module,"atomic_write",side_effect=fail_only_last):
            with self.assertRaises(OSError):
                module.apply_changes(self.home,{original:b"new",added:b"created",failing:b"no"},False)
        self.assertEqual(original.read_bytes(),b"old")
        self.assertFalse(added.exists())
        self.assertFalse(failing.exists())

    def load_installer(self):
        spec = importlib.util.spec_from_file_location("team_installer_opus_team", INSTALL)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_new_files_installed(self):
        self.assertEqual(self.run_install().returncode, 0)
        for name in ("skills/opus-team/visual-work.md", "hooks/opus-team-readonly.py"):
            self.assertEqual((self.home/name).read_bytes(), (INSTALL.parent/name).read_bytes())
        record = json.loads((self.home/"opus-team-manifest.json").read_text())
        self.assertIn("hooks/opus-team-readonly.py", record["files"])
        self.assertIn("skills/opus-team/visual-work.md", record["files"])

    def test_upgrade_over_known_hash_without_manifest(self):
        module = self.load_installer()
        key = "skills/opus-team/SKILL.md"
        self.assertIn("883a132a28ef101a3ee307768764abfca8b5e99b89b09cc2182594e030e89d80", module.KNOWN_HASHES[key])
        skill = self.home/key
        skill.parent.mkdir(parents=True)
        old = b"stand-in for the claude.ai copy"
        skill.write_bytes(old)
        with patch.dict(module.KNOWN_HASHES, {key: {hashlib.sha256(old).hexdigest()}}):
            module.install(self.home, keep_model=True, dry_run=False)
        self.assertEqual(skill.read_bytes(), (INSTALL.parent/key).read_bytes())
        backup = next((self.home/"opus-team-backups").iterdir())
        self.assertEqual((backup/key).read_bytes(), old)

    def test_config_dir_note(self):
        other = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home.parent/"elsewhere"))
        self.assertIn("set CLAUDE_CONFIG_DIR", self.run_install("--dry-run", env=other).stdout)
        same = dict(os.environ, CLAUDE_CONFIG_DIR=str(self.home))
        self.assertNotIn("set CLAUDE_CONFIG_DIR", self.run_install("--dry-run", env=same).stdout)

    def test_agent_frontmatter(self):
        for role, effort, hooked in (("haiku", "medium", True), ("sonnet", "medium", False), ("review", "high", True)):
            with self.subTest(role=role):
                head = (INSTALL.parent/"agents"/f"opus-team-{role}.md").read_text().split("\n---\n")[0]
                self.assertIn(f"\neffort: {effort}", head)
                self.assertEqual("PreToolUse:" in head, hooked)
                self.assertEqual("/hooks/opus-team-readonly.py" in head, hooked)

    def test_bad_parent_blocks_all_writes(self):
        (self.home/"agents").write_text("not a directory")
        self.assertNotEqual(self.run_install().returncode,0)
        self.assertFalse((self.home/"CLAUDE.md").exists())

if __name__ == "__main__":
    unittest.main()
