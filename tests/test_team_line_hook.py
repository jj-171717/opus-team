import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "hooks/opus-team-line.py"
LINE = "**Team:** Opus planned. Sonnet built it. Haiku wasn't needed."

ALLOWED = [
    LINE,
    "Done.\n\n" + LINE + "\n\n",
    "Done.\n\nTeam: opus planned, SONNET built, haiku wasn't needed.",
    "Done.\n\n> - __team__: Opus, Sonnet, Haiku.",
    "Done.\n\n**Team**: Opus planned.\nSonnet built it.\nHaiku wasn't needed.",
    "Done.\n\n**Team:**\n\n- Opus planned.\n- Sonnet built it.\n- Haiku wasn't needed.",
    "```sh\nls\n```\n\n" + LINE,
    "````\n```\n````\n" + LINE,
]

BLOCKED = [
    "Done.",
    "Opus, Sonnet and Haiku all helped.",
    "Our Team: Opus, Sonnet, Haiku.",
    "Done.\n\n**Team:** Opus planned. Sonnet built it.",
    "Opus and Sonnet and Haiku.\n\n**Team:** Opus did it all.",
    LINE + "\n\n" + "More text. " * 100,
    LINE + "\n\nTeam: see above.",
    "```\n" + LINE + "\n```",
    "Example:\n\n~~~text\n" + LINE + "\n~~~",
    "```\n" + LINE,
]


def run(payload):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    result = subprocess.run([sys.executable, str(HOOK)], input=text,
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 0 and not result.stderr, result
    return json.loads(result.stdout) if result.stdout else None


def stop(message, **extra):
    return run({"hook_event_name": "Stop", "last_assistant_message": message, **extra})


class TeamLineHookTest(unittest.TestCase):
    def test_allowed(self):
        for message in ALLOWED:
            with self.subTest(message=message):
                self.assertIsNone(stop(message))

    def test_blocked(self):
        for message in BLOCKED:
            with self.subTest(message=message):
                output = stop(message)
                self.assertEqual(output["decision"], "block")
                self.assertIn("**Team:**", output["reason"])

    def test_blocks_only_once(self):
        self.assertIsNone(stop("Done.", stop_hook_active=True))

    def test_nothing_to_check(self):
        for message in (None, "", "  \n", 5, ["Done."]):
            with self.subTest(message=message):
                self.assertIsNone(stop(message))
        self.assertIsNone(run({"hook_event_name": "Stop"}))

    def test_fails_open(self):
        for payload in ("", "not json", "[]", "null", "{}", '{"hook_event_name": "PreToolUse"}'):
            with self.subTest(payload=payload):
                self.assertIsNone(run(payload))

    def test_session_start(self):
        output = run({"hook_event_name": "SessionStart", "source": "startup"})["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "SessionStart")
        for words in ("opus-team:opus-team", "**Team:**", "wasn't needed"):
            self.assertIn(words, output["additionalContext"])


class PluginFilesTest(unittest.TestCase):
    def test_files_parse_and_script_exists(self):
        load = lambda path: json.loads((ROOT / path).read_text(encoding="utf-8"))
        self.assertEqual(load(".claude-plugin/plugin.json")["name"], "opus-team")
        self.assertEqual(load(".claude-plugin/marketplace.json")["plugins"][0]["source"], "./")
        hooks = load("hooks/hooks.json")["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "Stop"})
        for groups in hooks.values():
            command = groups[0]["hooks"][0]["command"]
            script = command.split("${CLAUDE_PLUGIN_ROOT}/", 1)[1].rstrip('"')
            self.assertTrue((ROOT / script).is_file(), script)


if __name__ == "__main__":
    unittest.main()
