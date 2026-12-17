import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.plans import Plans
from jp_core.plan_activities import PlanActivities
from jp_core.goal_cycle import GoalCycle
from test_plans import Model

class GoalCycleTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'cycle'))
        self.p=Plans(self.g)
        self.a=PlanActivities(self.g)
        self.c=GoalCycle(self.g)
    def hire(self,pid):
        self.g.m.hire(pid,0,'hire-'+pid)
        if pid=='wu': self.g.m.appoint(pid,'dept_research')
    def state(self,pid):
        return next(r for r in self.c.tick() if r['person_id']==pid)
    def test_new_employee_needs_plan(self):
        self.hire('hammond')
        before=self.g.fingerprint()
        self.assertEqual(self.state('hammond')['state'],'planning_required')
        self.assertEqual(self.c.requests()[0]['person_id'],'hammond')
        self.assertEqual(before,self.g.fingerprint())
        self.c.tick()
        self.assertEqual(len(self.c.history('hammond')),1)
    def test_draft_ready(self):
        self.hire('hammond')
        self.p.propose(Model(),'hammond')
        self.a.tick()
        self.g.m.advance(1)
        self.assertEqual(self.state('hammond')['state'],'draft_ready')
        self.assertIsNone(self.state('hammond')['goals'][0]['progress'])
        self.assertEqual(self.c.requests(),[])
    def test_rejection_hold(self):
        self.hire('wu')
        pid=self.p.propose(Model(),'wu')['plan']['plan_id']
        self.a.tick()
        self.g.m.advance(1)
        self.a.reject(pid)
        self.assertEqual(self.state('wu')['state'],'rejected_hold')
        self.g.m.advance(2)
        self.assertEqual(self.state('wu')['state'],'rejected_hold')
        self.g.m.buy_stock('lab_supplies',60,10000,'stock')
        self.assertEqual(self.state('wu')['state'],'planning_required')
    def test_research_completion_replan(self):
        self.hire('wu')
        self.g.m.buy_stock('lab_supplies',2,10000,'stock')
        self.g.m.start_project('research_specimen',1,500000,3,2)
        self.assertEqual(self.state('wu')['state'],'waiting_for_conditions')
        self.g.m.advance(1)
        row=self.state('wu')
        self.assertEqual(row['state'],'planning_required')
        self.assertEqual(row['goals'][0]['progress'],16)
        self.assertIn('research_progress:stock_research_ancient_dna',row['candidate_ids'])
        self.assertEqual(row['updated_date'],'1985-01-02')
    def test_completed_action_then_next_plan(self):
        self.hire('wu')
        pid=self.p.propose(Model(),'wu')['plan']['plan_id']
        self.a.tick()
        self.g.m.advance(1)
        self.a.approve(pid,self.a.preview(pid))
        self.assertEqual(self.state('wu')['state'],'planning_required')
        self.assertIn('research_progress:start_research_specimen',self.state('wu')['candidate_ids'])
    def test_unavailable_and_isolation(self):
        self.hire('wu')
        self.c.tick()
        with self.g.m.transaction():
            e=self.g.m.snapshot()[1]['wu']
            e['state']['alive']=False
            self.g.m.save(e)
        self.assertEqual(self.state('wu')['state'],'unavailable')
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        self.assertEqual(GoalCycle(other).tick(),[])
    def test_all_research_achieved(self):
        self.hire('wu')
        with self.g.m.transaction():
            for e in self.g.m.snapshot()[1].values():
                if e['entity_type']=='research':
                    e['state']['status']='completed'
                    self.g.m.save(e)
        row=self.state('wu')
        self.assertEqual(row['state'],'goals_achieved')
        self.assertEqual(row['goals'][0]['progress'],100)
