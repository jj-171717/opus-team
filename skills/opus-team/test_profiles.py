"""Check actual dispatch names and native agent files without starting any models."""
import json
import tomllib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import team

ROOT = Path(__file__).resolve().parent


class ProfileTests(unittest.TestCase):
    def plan(self,kind,*flags):
        with tempfile.TemporaryDirectory() as work:
            from test_research import ready
            subprocess.run(['git','init','-q'],cwd=work,check=True)
            ready(Path(work),'route',kind)
            command = [sys.executable,'-B',str(ROOT/'team.py'),'plan',kind,'--run','route','--details',*flags]
            return json.loads(subprocess.check_output(command,cwd=work,text=True))

    def test_native_dispatch(self):
        plan = self.plan('complex')
        self.assertEqual(plan['version'],'4.0.0')
        self.assertEqual(plan['decision'],'dispatch')
        self.assertEqual(plan['waves'],[[job['role'] for job in wave] for wave in plan['jobs']])
        jobs = {job['role']:job for wave in plan['jobs'] for job in wave}
        self.assertNotEqual(jobs['auditor']['agent'],jobs['engineer']['agent'])
        self.assertTrue(jobs['engineer']['write'])
        self.assertFalse(jobs['auditor']['write'])
        self.assertEqual(jobs['critical']['effort'],'xhigh')
        self.assertEqual(len(jobs),8)

    def test_no_phantom_dispatch(self):
        self.assertEqual(self.plan('trivial')['jobs'],[])
        self.assertEqual(self.plan('complex','--risk','high','--remaining','1000')['jobs'],[])
        self.assertEqual(self.plan('feature','--verified')['jobs'],[])

    def test_unity_writer_and_limits(self):
        import roster
        writers = {name for name in roster.LIMITS if roster.profile(name)['write']}
        self.assertEqual(writers,{'engineer','builder','tests','unity','docs'})
        for kind in team.ROUTES:
            for mode in team.MODES:
                for wave in team.plan(kind,mode,0):
                    for role in wave:
                        self.assertIn(role,roster.LIMITS)
        self.assertEqual(len(roster.LIMITS),28)

    def test_worker_files(self):
        import roster
        agents = ROOT if roster.TEAM=='astra' else ROOT.parents[1]/'agents'
        self.assertEqual(roster.audit(agents),[])
        for name in roster.JOBS:
            job = roster.profile(name)
            if roster.TEAM=='astra':
                config = tomllib.loads((agents/(job['agent']+'.toml')).read_text())
                self.assertEqual(config['model'],job['model'])
                self.assertEqual(config['model_reasoning_effort'],job['native_effort'])
            else:
                body = (agents/(job['agent']+'.md')).read_text()
                self.assertIn('model: '+job['model']+'\n',body)
                self.assertEqual('Edit, Write' not in body,job['write'])

    def test_host_models(self):
        import roster
        roles = [roster.profile(key) for key in roster.LIMITS]
        self.assertEqual(len({job['agent'] for job in roles}),3)
        self.assertEqual({job['effort'] for job in roles},{'low','medium','high','xhigh'})
        models = ('haiku','sonnet') if roster.TEAM=='opus' else ('gpt-6-luna','gpt-6.2-sol')
        self.assertEqual(roster.profile('scout')['model'],models[0])
        self.assertEqual(roster.profile('review')['model'],models[1])
        self.assertEqual(roster.profile('builder')['model'],models[1])

    def test_missing_agents_are_reported(self):
        import roster
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(len(roster.audit(Path(folder))),3)
