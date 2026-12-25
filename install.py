#!/usr/bin/env python3
"""Install only the Opus Team user-level skill, agents and default guidance."""
import argparse
import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
START = "<!-- opus-team:begin -->"
END = "<!-- opus-team:end -->"
BLOCK = f"""{START}
## Opus Team (default workflow)
For substantial work in Claude Code, use the opus-team skill: Opus leads planning and final decisions; delegate discovery/routine checks to opus-team-haiku, implementation and behavioral tests to opus-team-sonnet, and independent review to opus-team-review. Escalate failed or ambiguous checks Haiku → Sonnet → Opus. For trivial tasks answer directly. Respect task scope, permissions, and project rules; avoid overlapping writes. Workers follow their assigned role and do not invoke the lead workflow recursively.
{END}"""

def install(home: Path, keep_model: bool, dry_run: bool) -> None:
    home = home.expanduser().absolute()
    mappings = {home / "skills/opus-team/SKILL.md": ROOT / "skills/opus-team/SKILL.md"}
    mappings.update({home / "agents" / p.name: p for p in (ROOT / "agents").glob("*.md")})
    changes = {}
    for dest, src in mappings.items():
        data = src.read_bytes()
        if dest.exists() and dest.read_bytes() != data:
            raise ValueError(f"Existing different file: {dest}; review before installing")
        if not dest.exists():
            changes[dest] = data
    guide = home / "CLAUDE.md"
    old = guide.read_text(encoding="utf-8") if guide.exists() else ""
    if START in old or END in old:
        if old.count(START) != 1 or old.count(END) != 1 or old.index(START) > old.index(END):
            raise ValueError("Malformed existing Opus Team instruction block")
        new = old[:old.index(START)] + BLOCK + old[old.index(END)+len(END):]
    else:
        new = old + ("" if not old or old.endswith("\n\n") else "\n" if old.endswith("\n") else "\n\n") + BLOCK + "\n"
    if new != old:
        changes[guide] = new.encode("utf-8")
    settings = home / "settings.json"
    if not keep_model:
        config = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
        if not isinstance(config, dict):
            raise ValueError("Existing settings.json is not a JSON object")
        if config.get("model") != "opus":
            config["model"] = "opus"
            changes[settings] = (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    for dest in changes:
        if dest.is_symlink() or any(p.is_symlink() for p in dest.parents if p == home or home in p.parents):
            raise ValueError(f"Refusing to edit a symbolic link: {dest}")
    if not changes:
        print("Opus Team already installed; no changes.")
        return
    for dest in changes:
        print(("Would update " if dry_run else "Update ") + str(dest))
    if dry_run:
        return
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = home / "opus-team-backups" / stamp
    # Back up before any writes. Keep backups private (settings may contain secrets).
    backup.mkdir(parents=True, mode=0o700)
    for dest in changes:
        if dest.exists():
            saved = backup / dest.relative_to(home)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest, saved)
    for dest, data in changes.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        mode = dest.stat().st_mode & 0o777 if dest.exists() else 0o600
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as fp:
            tmp = Path(fp.name)
            fp.write(data)
        try:
            os.chmod(tmp, mode)
            os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
    print(f"Installed. Backup directory: {backup}\nRestart Claude Code to verify.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude-dir", type=Path, default=Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"))
    parser.add_argument("--keep-model", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    ns = parser.parse_args()
    try:
        install(ns.claude_dir, ns.keep_model, ns.dry_run)
    except (OSError, ValueError) as e:
        parser.exit(1, f"Install stopped: {e}\n")

if __name__ == "__main__":
    main()
