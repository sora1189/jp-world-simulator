import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.activity_queue import ActivityQueue

class ActivityQueueTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'queue'))
        self.q=ActivityQueue(self.g)
    def staff(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
    def test_no_head(self):
        self.assertEqual(self.q.tick(),[])
    def test_schedule_once(self):
        self.staff()
        before=self.g.fingerprint()
        a=self.q.tick()
        self.assertEqual(a[0]['due_date'],'1985-01-08')
        self.assertEqual(a,self.q.tick())
        self.assertEqual(self.g.fingerprint(),before)
    def test_due_and_acknowledge(self):
        self.staff()
        self.q.tick()
        self.g.m.advance(7)
        before=self.g.fingerprint()
        tasks=self.q.tick()
        report=next(t for t in tasks if t['status']=='review_required')
        self.assertEqual(report['details']['candidates'][0]['option']['quantity'],60)
        self.assertEqual(self.q.acknowledge(report['task_id'])['action_executed'],False)
        self.assertEqual(self.g.fingerprint(),before)
        with self.assertRaises(ValueError):
            self.q.acknowledge(report['task_id'])
    def test_no_candidates_auto_complete(self):
        self.staff()
        self.g.m.buy_stock('lab_supplies',60,10000,'stock')
        self.g.m.start_project('research_specimen',30,500000,3,2)
        self.q.tick()
        self.g.m.advance(7)
        self.assertTrue(any(t['status']=='completed' for t in self.q.tick()))
    def test_changed_candidate_cancels_report(self):
        self.staff()
        self.q.tick()
        self.g.m.advance(7)
        report=next(t for t in self.q.tick() if t['status']=='review_required')
        self.g.m.buy_stock('lab_supplies',60,10000,'stock')
        with self.assertRaises(ValueError):
            self.q.acknowledge(report['task_id'])
        self.assertTrue(any(t['status']=='cancelled' for t in self.q.tick()))
    def test_reassignment(self):
        self.staff()
        self.q.tick()
        self.g.m.hire('hammond',0,'h')
        self.g.m.appoint('hammond','dept_research')
        rows=self.q.tick()
        self.assertTrue(any(t['status']=='cancelled' and t['head_id']=='wu' for t in rows))
        self.assertTrue(any(t['status']=='pending' and t['head_id']=='hammond' for t in rows))
    def test_daily_reviews_without_duplicate_reports(self):
        self.staff()
        self.q.tick()
        self.g.m.advance(21)
        rows=self.q.tick()
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(t['status']=='review_required' for t in rows),1)
        self.assertEqual(sum(t['status']=='completed' for t in rows),2)
        self.assertEqual(next(t for t in rows if t['status']=='pending')['due_date'],'1985-01-29')
        self.assertEqual(rows,self.q.tick())
    def test_restart_and_world_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'queue.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'one')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                expected=ActivityQueue(g).tick()
            finally:
                s.close()
            s=WorldStore(path)
            try:
                self.assertEqual(ActivityQueue(CommandGateway(s,wid)).tick(),expected)
                other=create_scenario(s,'two')
                self.assertEqual(ActivityQueue(CommandGateway(s,other)).tick(),[])
            finally:
                s.close()
