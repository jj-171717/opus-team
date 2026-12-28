"""Build the search fixture from a fixed seed and return the correct answers."""
import json
from pathlib import Path
import random

SEED = 20261228
SERVICES = ["billing", "catalog", "checkout", "identity", "ledger", "mailer",
            "orders", "payments", "refunds", "search", "shipping", "support"]
MODULES_PER_SERVICE = 23
LOG_FILES = 4
LINES_PER_LOG = 5000


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_config(root, rng):
    """Only base.json and then production.json are loaded; the rest are decoys."""
    base_retries, production_timeout = rng.randint(2, 4), rng.randint(1300, 1700)
    write(root, "config/base.json", json.dumps({"payment_retry_limit": base_retries, "session_timeout_seconds": 900}, indent=2))
    write(root, "config/production.json", json.dumps({"session_timeout_seconds": production_timeout}, indent=2))
    write(root, "config/staging.json", json.dumps({"payment_retry_limit": 9, "session_timeout_seconds": 60}, indent=2))
    write(root, "config/legacy/production.json", json.dumps({"payment_retry_limit": 7, "session_timeout_seconds": 3600}, indent=2))
    write(root, "app/__init__.py", "")
    write(root, "app/config.py", '''import json
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config"


def load(environment="production"):
    """Settings from base.json, overridden by the environment's file."""
    settings = json.loads((CONFIG / "base.json").read_text())
    settings.update(json.loads((CONFIG / f"{environment}.json").read_text()))
    return settings
''')
    return {"payment_retry_limit": base_retries, "session_timeout_seconds": production_timeout}


def module_source(service, number, rng, calls_checksum):
    lines = [f'"""{service} helpers, part {number}."""']
    if calls_checksum:
        lines.append("from common.checksum import legacy_checksum")
    elif rng.random() < 0.15:
        lines.append("from common.checksum import checksum")
    for index in range(rng.randint(3, 7)):
        lines += ["", "", f"def {service}_step_{number}_{index}(payload):"]
        if rng.random() < 0.1:
            lines.append("    # legacy_checksum(payload) was removed here")
        lines.append(f"    total = sum(payload) * {rng.randint(2, 97)}")
        lines.append(f"    return total % {rng.randint(101, 9973)}")
    if calls_checksum:
        lines += ["", "", f"def {service}_seal_{number}(payload):", "    return legacy_checksum(payload)"]
    return "\n".join(lines) + "\n"


def write_services(root, rng):
    write(root, "common/__init__.py", "")
    write(root, "common/checksum.py", '''def checksum(payload):
    return sum(payload) % 65521


def legacy_checksum(payload):
    """Deprecated: use checksum()."""
    return sum(payload) % 255
''')
    modules = [(service, number) for service in SERVICES for number in range(MODULES_PER_SERVICE)]
    callers = set(rng.sample(modules, 7))
    for service in SERVICES:
        write(root, f"services/{service}/__init__.py", "")
    for service, number in modules:
        source = module_source(service, number, rng, (service, number) in callers)
        write(root, f"services/{service}/part_{number:02}.py", source)
    return sorted(f"services/{service}/part_{number:02}.py" for service, number in callers)


def log_line(rng, second, request_id):
    stamp = f"2026-03-{1 + second // 86400:02}T{second // 3600 % 24:02}:{second // 60 % 60:02}:{second % 60:02}Z"
    level = rng.choices(["INFO", "WARN", "ERROR"], weights=[90, 7, 3])[0]
    codes = {"INFO": ["OK"], "WARN": ["E4017", "E2001"], "ERROR": ["E5003", "E40170", "E2001"]}
    code = rng.choice(codes[level])
    return f"{stamp} {level} {rng.choice(SERVICES)} request={request_id} code={code} ms={rng.randint(1, 900)}"


def write_logs(root, rng):
    total = LOG_FILES * LINES_PER_LOG
    seconds = sorted(rng.sample(range(20 * 86400), total))
    lines = [log_line(rng, second, f"req-{rng.getrandbits(40):010x}-{i}") for i, second in enumerate(seconds)]
    errors = sorted(rng.sample(range(total // 10, total), 37))
    for index in errors:
        stamp, _, service, request, _, took = lines[index].split()
        lines[index] = f"{stamp} ERROR {service} {request} code=E4017 {took}"
    # Each file covers interleaved times, so the earliest line is not simply in the first file.
    files = [[] for _ in range(LOG_FILES)]
    for index, line in enumerate(lines):
        files[rng.randrange(LOG_FILES) if index != errors[0] else LOG_FILES - 1].append(line)
    for number, content in enumerate(files):
        write(root, f"logs/app-{number}.log", "\n".join(content) + "\n")
    first = lines[errors[0]].split()[3].split("=")[1]
    return {"e4017_error_count": len(errors), "first_e4017_request_id": first}


def generate(destination):
    root, rng = Path(destination), random.Random(SEED)
    answers = write_config(root, rng)
    answers["legacy_checksum_callers"] = write_services(root, rng)
    answers.update(write_logs(root, rng))
    write(root, "README.md", "# Shop platform\n\nServices live in services/, settings are loaded by app/config.py, logs are in logs/.\n")
    return answers
