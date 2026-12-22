import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.goals import Goals
from jp_core.plans import Plans,options
from jp_core.plan_activities import PlanActivities
from jp_core.goal_cycle import GoalCycle
from jp_core.relationships import proposal,approve
from jp_core.dialogue import speaker_context
from test_plans import Model

class GoalRelationshipsTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'relationship goals'))
        for pid in ('nedry','wu','hammond'):
            self.g.m.hire(pid,0,'hire-'+pid)
        self.g.m.appoint('wu','dept_research')
        self.goals=Goals(self.g)
    def change(self,pid,action,n=1,target='player'):
        for _ in range(n):
            approve(self.g,proposal(self.g,pid,target,action))
    def test_normal_goals_unchanged(self):
        self.assertEqual(self.goals.view('wu')[0]['priority'],90)
        self.assertEqual([x['goal_id'] for x in self.goals.view('nedry')],['work_conditions','compensation'])
    def test_strain_changes_priority_and_creates_discussion(self):
        self.change('nedry','disagreement',5)
        rows=self.goals.view('nedry')
        self.assertEqual([(x['goal_id'],x['priority']) for x in rows],
            [('relationship_repair',100),('compensation',95),('work_conditions',75)])
        self.assertEqual(options(self.g,'nedry')[0]['kind'],'discussion_only')
        self.assertNotIn('option',options(self.g,'nedry')[0])
        self.assertEqual(rows[0]['evidence']['triggered_by'],['conflict'])
    def test_repair_and_support(self):
        self.change('nedry','disagreement',5)
        self.change('nedry','apologize')
        self.assertEqual(self.goals.view('nedry')[0]['priority'],90)
        self.change('nedry','support',3)
        self.assertEqual(self.goals.view('nedry')[0]['priority'],95)
        self.assertNotIn('relationship_repair',[x['goal_id'] for x in self.goals.view('nedry')])
    def test_direction_and_privacy(self):
        self.change('nedry','disagreement',5,target='hammond')
        self.assertEqual(self.goals.view('nedry')[0]['priority'],90)
        self.change('nedry','disagreement',5)
        self.assertNotIn('relationship_repair',str(speaker_context(self.g,'hammond')))
        self.assertIn('relationship_repair',str(speaker_context(self.g,'nedry')))
    def test_replan_after_new_priority(self):
        p=Plans(self.g)
        a=PlanActivities(self.g)
        c=GoalCycle(self.g)
        p.propose(Model(),'nedry')
        a.tick()
        self.g.m.advance(1)
        self.assertEqual(next(x for x in c.tick() if x['person_id']=='nedry')['state'],'draft_ready')
        self.change('nedry','disagreement',5)
        a.tick()
        self.assertEqual(next(x for x in c.tick() if x['person_id']=='nedry')['state'],'planning_required')
        result=p.propose(Model(),'nedry')
        self.assertEqual(result['plan']['selected']['goal_id'],'relationship_repair')
        a.tick()
        self.g.m.advance(1)
        self.assertIn('discussion_requested',[x['status'] for x in a.list()])
    def test_pending_request_revalidated(self):
        p=Plans(self.g)
        a=PlanActivities(self.g)
        pid=p.propose(Model(),'wu')['plan']['plan_id']
        a.tick()
        self.g.m.advance(1)
        expected=a.preview(pid)
        self.change('wu','disagreement',5)
        with self.assertRaises(ValueError): a.approve(pid,expected)
        a.tick()
        self.assertEqual(a._get(pid)['status'],'cancelled')
    def test_review_records_changes_only(self):
        self.goals.review('nedry')
        self.change('nedry','disagreement',5)
        before=self.g.fingerprint()
        self.assertTrue(self.goals.review('nedry')['changed'])
        self.assertFalse(self.goals.review('nedry')['changed'])
        self.assertEqual(before,self.g.fingerprint())
    def test_world_isolation(self):
        self.change('nedry','disagreement',5)
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        other.m.hire('nedry',0,'hire-nedry')
        self.assertEqual(Goals(other).view('nedry')[0]['priority'],90)
