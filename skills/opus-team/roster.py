"""Native worker definitions and offline installation checks."""
import argparse
import hashlib
import json
from pathlib import Path

TEAM = 'opus'
VERSION = '4.0.0'
WRITERS = {'engineer','builder','tests','unity','docs'}
RUNTIME = ('team.py','check.py','board.py','guard.py','brief.py','loop.py',
           'routing.py','spending.py','suite.py','roster.py','research.py','compare.py','gate.py','WEB-GAMES.md')

ROLES = {
    "low": {
        "scout": "Research the task first. Compare plausible solutions, cite sources, recommend one and give a test.",
        "inventory": "Map dependencies, versions and relevant configuration.",
        "logs": "Extract the earliest causal error and remove secrets.",
        "coverage": "Find existing tests and identify uncovered requirements.",
        "scope": "Turn the request into observable acceptance checks and exclusions.",
    },
    "medium": {
        "builder": "Implement the smallest change in assigned source files.",
        "tests": "Write deterministic regression tests in assigned test files.",
        "docs": "Update assigned documentation with verified examples.",
        "runner": "Run only the lead-approved local test commands and report exit codes.",
        "compat": "Trace callers for breaking changes and missing migration steps.",
    },
    "high": {
        "debug": "Rank causes, trace the failing path and propose a discriminating check.",
        "review": "Independently inspect the patch against acceptance checks and cite defects.",
        "edge": "Construct counterexamples involving empty inputs, retries and state changes.",
        "performance": "Identify repeated work, estimate scaling and propose a benchmark.",
        "architecture": "Compare two designs against actual project constraints and failure modes.",
    },
}
ROLES['medium']['unity'] = 'Implement scoped Unity changes. Respect serialization, prefab references and lifecycle.'
ROLES['high'].update({
    'mobile':'Check safe areas, input targets, allocations and frame spikes. Identify needed device tests.',
    'gameplay':'Trace first action, feedback, failure recovery and end conditions.',
    'ux':'Trace touch and keyboard flows, accessibility and ambiguous affordances.',
    'art':'Review visual hierarchy, lighting and consistency against supplied references.',
    'economy':'Calculate resource sources, sinks and progression bottlenecks from actual values.',
    'retention':'Identify reasons to return and likely early exits. Mark behavioral predictions as hypotheses.',
    'monetization':'Inspect purchase clarity, free progression and duplicate grants. Never make purchases.',
})
ROLES['xhigh'] = {
    'critic':'Evaluate the player journey independently. Rank three fixes using observable evidence.',
    'critical':'Challenge the design with failure scenarios and check each requirement against the diff.',
}
LIMIT = dict(low=6, medium=14, high=22, xhigh=28)
LIMITS = {name: LIMIT[level] for level,roles in ROLES.items() for name in roles}
SPECIALISTS = {
    'planner': 'Define dependencies, constraints, alternatives and falsifiable acceptance checks.',
    'engineer': 'Resolve the hardest implementation issue in assigned files and justify the tradeoff.',
    'auditor': 'Independently challenge the patch with counterexamples and verify the evidence.',
}
LIMITS.update(dict.fromkeys(SPECIALISTS,22))
JOBS = {name:(level,job) for level,roles in ROLES.items() for name,job in roles.items()}
JOBS.update({name:('high',job) for name,job in SPECIALISTS.items()})


NATIVE = {'scout': ('opus-team-haiku', 'haiku', 'medium'), 'builder': ('opus-team-sonnet', 'sonnet', 'medium'), 'review': ('opus-team-review', 'sonnet', 'high')}
HASHES = {'opus-team-haiku.md': '8e0ceb4b1338dac7c8aafbb2be8e83f419cf54ebb585c2228c88a76549ed36f1', 'opus-team-review.md': 'adb3179d572942fae70edc572d44a9977713ef9f1390a13d1f8e447e5ae4eb8e', 'opus-team-sonnet.md': 'df87b802bdb5bf022a7e20ec3513d0b96ccc6361aede3edf38c014c37860cf4b'}


def worker(name):
    if name in WRITERS:
        return 'builder'
    if JOBS[name][0]=='low' or name in ('runner','compat'):
        return 'scout'
    return 'review'


def profile(name):
    effort,job = JOBS[name]
    agent,model,configured = NATIVE[worker(name)]
    return dict(role=name,agent=agent,model=model,effort=effort,native_effort=configured,
                write=name in WRITERS,max_turns=LIMITS[name],brief=job)


def audit(root):
    issues = []
    for name,expected in HASHES.items():
        path = root/name
        try:
            if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
                issues.append(name)
        except OSError:
            issues.append(name)
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['verify'])
    parser.add_argument('agents',type=Path)
    problems = audit(parser.parse_args().agents)
    print(json.dumps(dict(team=TEAM,version=VERSION,checked=len(HASHES),mismatches=problems)))
    raise SystemExit(int(bool(problems)))


if __name__=='__main__':
    main()
