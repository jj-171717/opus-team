#!/usr/bin/env python3
"""Install only the Opus Team user-level skill, agents and default guidance."""
import argparse
import hashlib
import datetime
import json
import os
from pathlib import Path
import shutil
import tempfile

ROOT = Path(__file__).resolve().parent
TEAM = 'opus-team'
HOOK = 'hooks/opus-team-readonly.py'
# Earlier released versions of each file, safe to upgrade even without a manifest.
KNOWN_HASHES = {
    'skills/opus-team/SKILL.md': {
        '37e71e2329a4127d0bb83379ba62ee291eec4454d3d70abc52aa019ab059fbd8',
        '280572d113748fc16295bbb2c97639e98652fa90b91f193310626f3d787b0da7',
        '8874f91ad74aa93543c568d7ad8bd1273dca7a03a70094cca09e60d811fde951',  # v1.1 zip
        '81e5c4aff6837bf678a6fda0f38f3cce6bc2669f4bfb5b64fc4a8efb7335e83b',
        'eee0af89e4c95941424c581255b90e2e9df0ed74fe990806e90887406819d1eb',
        '883a132a28ef101a3ee307768764abfca8b5e99b89b09cc2182594e030e89d80',  # claude.ai copy
        '0d5dee482aacd156523f2fb47e7049ec508007a9feed699e8927fc3f0d665a3f',
    },
    'agents/opus-team-haiku.md': {'1fa4b4c7f3000d27bfe7919b4077843bdd195c51f07f38377df4f348b3eeec84'},
    'agents/opus-team-review.md': {'8db0ee62495954c4ec6409dceb5c45359fe6242191e9500e8e510de31e5c1c4c'},
    'agents/opus-team-sonnet.md': {'e363212193559784275b2d94fb559db738a3e631f23f2930257dfe25265e7a28'},
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def validate_path(path):
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"Refusing linked path: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    for parent in path.parents:
        if parent.exists() and not parent.is_dir():
            raise ValueError(f"Expected a directory: {parent}")

def managed_changes(home, mapping):
    manifest = home / (TEAM + "-manifest.json")
    validate_path(manifest)
    prior = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    if not isinstance(prior, dict) or (prior and (prior.get("schema") != 1 or not isinstance(prior.get("files"), dict))):
        raise ValueError("Invalid team manifest")
    previous = prior.get("files", {})
    new = {}
    changes = {}
    for dest, src in mapping.items():
        validate_path(dest)
        key = src.relative_to(ROOT).as_posix()
        data = src.read_bytes()
        new[key] = digest(data)
        if dest.exists():
            old = dest.read_bytes()
            if old != data:
                if digest(old) not in {previous.get(key), *KNOWN_HASHES.get(key, ())}:
                    raise ValueError(f"Locally customized or unknown file: {dest}")
                changes[dest] = data
        else:
            changes[dest] = data
    record = (json.dumps({"schema": 1, "files": new}, indent=2, sort_keys=True) + "\n").encode()
    if not manifest.exists() or manifest.read_bytes() != record:
        changes[manifest] = record
    return changes

def atomic_write(path, data, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
        fp.write(data)
    try:
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

def apply_changes(home, changes, dry_run):
    # Preflight every target including the backup parent. Snapshot before writes.
    base = home / (TEAM + "-backups")
    validate_path(base / "check-file")
    originals = {}
    for p in changes:
        validate_path(p)
        originals[p] = (p.read_bytes(), p.stat().st_mode & 0o777) if p.exists() else (None, 0o600)
    if not changes:
        print(TEAM + " already installed; no changes.")
        return
    for p in changes:
        print(("Would update " if dry_run else "Update ") + str(p))
    if dry_run:
        return
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup = base / stamp
    # Backup file names mirror the Codex or Claude home, and external skill paths
    # are kept in a separate numbered slot. This directory is private.
    backup.mkdir(parents=True, mode=0o700)
    for i, (p, (data, mode)) in enumerate(originals.items()):
        if data is not None:
            saved = backup / p.relative_to(home) if p.is_relative_to(home) else backup / "external" / str(i) / p.name
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, saved)
    journal = []
    try:
        for p, data in changes.items():
            previous, mode = originals[p]
            # Detect concurrent edits made after snapshot, before replacement.
            validate_path(p)
            if (p.read_bytes() if p.exists() else None) != previous:
                raise ValueError(f"File changed during installation: {p}")
            p.parent.mkdir(parents=True, exist_ok=True)
            atomic_write(p, data, mode)
            journal.append(p)
    except (OSError, ValueError):
        failed = []
        for p in reversed(journal):
            previous, mode = originals[p]
            try:
                # Do not silently overwrite an outside edit after our write.
                if not p.exists() or p.read_bytes() != changes[p]:
                    raise OSError("File no longer matches installer output")
                if previous is None:
                    p.unlink()
                else:
                    atomic_write(p, previous, mode)
            except OSError:
                failed.append(str(p))
        if failed:
            raise OSError(f"Rollback incomplete: {failed}; backup: {backup}")
        print(f"Rolled back written files. Backup: {backup}")
        raise
    print(f"Installed. Backup directory: {backup}\nStart a fresh session to verify.")

START = "<!-- opus-team:begin -->"
END = "<!-- opus-team:end -->"
BLOCK = f"""{START}
## Opus Team (default workflow)
For substantial work in Claude Code, use the opus-team skill: Opus only plans and decides; it hands each checklist item to a fresh specialist with a brief and the earlier notes: opus-team-haiku scouts and runs routine checks, opus-team-sonnet builds and tests, opus-team-review checks independently. Escalate failed or ambiguous checks Haiku → Sonnet → Opus. For trivial tasks answer directly. Respect task scope, permissions, and project rules; avoid overlapping writes. Workers follow their assigned role and do not invoke the lead workflow recursively.
{END}"""

def install(home: Path, keep_model: bool, dry_run: bool) -> None:
    home = home.expanduser().absolute()
    files = ("skills/opus-team/SKILL.md", "skills/opus-team/board.py", "skills/opus-team/visual-work.md",
             "skills/opus-team/COORDINATION.md", HOOK)
    mappings = {home / name: ROOT / name for name in files}
    for role in ("opus-team-haiku", "opus-team-sonnet", "opus-team-review"):
        mappings[home / "agents" / f"{role}.md"] = ROOT / "agents" / f"{role}.md"
    changes = managed_changes(home, mappings)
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
        if config.get("env", {}).get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE") or os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE"):
            print("Warning: forced subagent model may override the team roles. Verify /tasks.")
        if config.get("model") != "opus":
            config["model"] = "opus"
            changes[settings] = (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    apply_changes(home, changes, dry_run)

def note_hook_location(home: Path):
    """The agents' hook command looks in CLAUDE_CONFIG_DIR or ~/.claude, not --claude-dir."""
    home = home.expanduser().absolute()
    hook_home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude").expanduser().absolute()
    if home.resolve() != hook_home.resolve():
        print(f"Note: set CLAUDE_CONFIG_DIR to {home} when running Claude Code, or the read-only helpers' Bash will be blocked.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude-dir", type=Path, default=Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"))
    parser.add_argument("--keep-model", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    ns = parser.parse_args()
    try:
        install(ns.claude_dir, ns.keep_model, ns.dry_run)
        note_hook_location(ns.claude_dir)
    except (OSError, ValueError) as e:
        parser.exit(1, f"Install stopped: {e}\n")

if __name__ == "__main__":
    main()
