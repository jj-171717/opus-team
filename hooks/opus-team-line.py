#!/usr/bin/env python3
"""Claude Code SessionStart and Stop hook for the Opus Team plugin.

SessionStart adds an instruction: load the skill and end every message with a
team line. Stop blocks once when the last message does not end with that line.

This proves the line exists, not that it is true. Anything that cannot be read is
let through with exit 0, so the hook can never trap a chat.
"""
import json
import re
import sys

INSTRUCTION = (
    "Opus Team: before your first reply, load the opus-team skill (opus-team:opus-team) with the "
    "Skill tool, even for a greeting. Quick questions and small one-step jobs are still answered "
    "directly, without helpers. End every message to the user with one line starting **Team:** "
    "which names Opus, Sonnet and Haiku and what each really did since your last message, saying "
    "\"wasn't needed\" for unused ones. Never credit work that did not happen. If the main session "
    "is not Opus, say which model it is."
)
REASON = (
    "Your message does not end with the team update. Send ONLY the missing line; do not repeat "
    "your answer. Say what each model really did since your previous message, \"wasn't needed\" "
    "if unused, and never credit work that did not happen. If the main session is not Opus, say "
    "which model it is. Format:\n"
    "**Team:** Opus <what it did>. Sonnet <what it did>. Haiku <what it did>."
)
TEAM_LINE = re.compile(r"[\s>*_#+-]*team[*_ \t]*:", re.IGNORECASE)
FENCE = re.compile(r"[\s>*+-]*(`{3,}|~{3,})(.*)")
MAX_UPDATE = 1000  # characters from the Team line to the end of the message


def ends_with_team_update(message):
    start, fence, outside, position = None, "", [], 0
    for line in message.rstrip().splitlines(keepends=True):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
        elif marker and not (marker[1][0] == "`" and "`" in marker[2]):
            fence = marker[1]
        else:
            if TEAM_LINE.match(line):
                start, outside = position, []
            outside.append(line)
        position += len(line)
    if start is None or position - start > MAX_UPDATE:
        return False
    update = "".join(outside)
    return all(re.search(rf"(?<![a-z]){name}(?![a-z])", update, re.IGNORECASE)
               for name in ("opus", "sonnet", "haiku"))


def respond(data):
    """Return the JSON to print, or None to stay silent."""
    event = data.get("hook_event_name")
    if event == "SessionStart":
        return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": INSTRUCTION}}
    if event == "Stop" and not data.get("stop_hook_active"):
        message = data.get("last_assistant_message")
        if isinstance(message, str) and message.strip() and not ends_with_team_update(message):
            return {"decision": "block", "reason": REASON}
    return None


def main():
    try:
        output = respond(json.load(sys.stdin))
        if output:
            print(json.dumps(output))
    except Exception:  # Fail open.
        pass


if __name__ == "__main__":
    main()
