import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.plans import Plans
from jp_core.plan_activities import PlanActivities
from test_plans import Model

class PersonalActivityTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'personal'))
        self.p=Plans(self.g)
        self.a=PlanActivities(self.g)
    def plan(self,pid):
        self.g.m.hire(pid,0,'hire-'+pid)
        if pid=='wu': self.g.m.appoint(pid,'dept_research')
        return self.p.propose(Model(),pid)['plan']['plan_id']
    def test_schedule_due_and_dedup(self):
        pid=self.plan('wu')
        before=self.g.fingerprint()
        rows=self.a.tick()
        self.assertEqual(rows[0]['due_date'],'1985-01-02')
        self.assertEqual(rows,self.a.tick())
        self.assertEqual(before,self.g.fingerprint())
        self.g.m.advance(1)
        self.assertEqual(self.a.list()[0]['status'],'approval_required')
        self.assertEqual(self.a.list()[0]['plan_id'],pid)
        self.assertFalse(self.a.list()[0]['details']['action_executed'])
    def test_draft_outline_only(self):
        self.plan('hammond')
        self.a.tick()
        self.g.m.advance(1)
        row=self.a.list()[0]
        self.assertEqual(row['status'],'draft_prepared')
        self.assertEqual(row['details']['outline'],['条件を確認する'])
        self.assertFalse(row['details']['action_executed'])
        before=self.g.fingerprint()
        self.assertEqual(self.a.list(),self.a.tick())
        self.assertEqual(before,self.g.fingerprint())
    def test_approval_once(self):
        pid=self.plan('wu')
        self.a.tick()
        with self.assertRaises(ValueError): self.a.preview(pid)
        self.g.m.advance(1)
        expected=self.a.preview(pid)
        cash=self.g.context()['cash_cents']
        self.a.approve(pid,expected)
        self.assertEqual(self.g.context()['cash_cents'],cash-600000)
        self.assertEqual(self.g.context()['inventory']['lab_supplies'],60)
        self.assertEqual(self.a.list()[0]['status'],'executed')
        with self.assertRaises(ValueError): self.a.approve(pid,expected)
    def test_stale_request(self):
        pid=self.plan('wu')
        self.a.tick()
        self.g.m.advance(1)
        expected=self.a.preview(pid)
        self.g.m.buy_stock('lab_supplies',60,10000,'external')
        with self.assertRaises(ValueError): self.a.approve(pid,expected)
        self.assertEqual(self.a.tick()[0]['status'],'cancelled')
    def test_rejection_terminal(self):
        pid=self.plan('wu')
        self.a.tick()
        self.g.m.advance(1)
        before=self.g.fingerprint()
        self.a.reject(pid)
        self.assertEqual(self.a.tick()[0]['status'],'rejected')
        self.assertEqual(before,self.g.fingerprint())
    def test_tampered_preview(self):
        pid=self.plan('wu')
        self.a.tick()
        self.g.m.advance(1)
        expected=self.a.preview(pid)
        expected['option']['command']['args']['quantity']=1
        before=self.g.fingerprint()
        with self.assertRaises(ValueError): self.a.approve(pid,expected)
        self.assertEqual(before,self.g.fingerprint())
    def test_restart_and_world_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'p.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'one')
                g=CommandGateway(s,wid)
                g.m.hire('hammond',0,'h')
                Plans(g).propose(Model(),'hammond')
                expected=PlanActivities(g).tick()
            finally:
                s.close()
            s=WorldStore(path)
            try:
                g=CommandGateway(s,wid)
                self.assertEqual(PlanActivities(g).tick(),expected)
                other=CommandGateway(s,create_scenario(s,'two'))
                self.assertEqual(PlanActivities(other).tick(),[])
            finally:
                s.close()
