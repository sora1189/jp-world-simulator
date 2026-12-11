import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.goals import Goals
from jp_core.dialogue import speaker_context

class GoalsTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'goals'))
        self.goals=Goals(self.g)
    def hire(self,p):
        self.g.m.hire(p,0,'hire-'+p)
    def test_unemployed_denied(self):
        with self.assertRaises(ValueError):
            self.goals.view('wu')
    def test_research_permission(self):
        self.hire('wu')
        row=self.goals.view('wu')[0]
        self.assertEqual(row['status'],'blocked')
        self.assertIsNone(row['progress'])
        self.assertNotIn('evidence',row)
        self.g.m.appoint('wu','dept_research')
        self.assertEqual(self.goals.view('wu')[0]['progress'],0)
    def test_research_progress_and_review(self):
        self.hire('wu')
        self.g.m.appoint('wu','dept_research')
        before=self.g.fingerprint()
        self.assertTrue(self.goals.review('wu')['changed'])
        self.assertFalse(self.goals.review('wu')['changed'])
        self.assertEqual(self.g.fingerprint(),before)
        self.g.m.start_project('research_specimen',1,500000,3)
        self.g.m.advance(1)
        r=self.goals.review('wu')
        self.assertTrue(r['changed'])
        self.assertEqual(r['goals'][0]['progress'],16)
        self.assertEqual(r['goals'][0]['evidence']['completed_projects'],1)
    def test_salary_and_privacy(self):
        self.hire('nedry')
        self.hire('hammond')
        row=self.goals.view('nedry')[1]
        self.assertEqual(row['progress'],80)
        with self.g.m.transaction():
            e=self.g.m.snapshot()[1]['nedry']
            e['state']['annual_salary_cents']=7500000
            self.g.m.save(e)
        self.assertEqual(self.goals.view('nedry')[1]['status'],'achieved')
        self.assertNotIn('75000',str(speaker_context(self.g,'hammond')))
        self.assertIn('compensation',str(speaker_context(self.g,'nedry')))
    def test_manual_goals_not_falsely_completed(self):
        for pid in ('hammond','muldoon','arnold'):
            self.hire(pid)
            row=self.goals.view(pid)[0]
            self.assertEqual(row['status'],'unmeasured')
            self.assertIsNone(row['progress'])
    def test_legacy_override(self):
        self.hire('wu')
        with self.g.m.transaction():
            e=self.g.m.snapshot()[1]['wu']
            e['state']['personal_goals']=['新目標']
            self.g.m.save(e)
        rows=self.goals.view('wu')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['title'],'新目標')
        self.assertEqual(rows[0]['status'],'unmeasured')
    def test_world_isolation(self):
        self.hire('wu')
        self.goals.review('wu')
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        other.m.hire('wu',0,'wu')
        self.assertTrue(Goals(other).review('wu')['changed'])
