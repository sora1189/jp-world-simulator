import unittest
import tempfile
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.autonomy import Autonomy

class AutonomyTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'autonomy'))
        self.a=Autonomy(self.g)
    def staff(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
    def test_no_head(self):
        self.assertFalse(self.a.scan()['changed'])
        self.assertEqual(self.a.history(),[])
    def test_dedup_and_no_mutation(self):
        self.staff()
        before=self.g.fingerprint()
        first=self.a.scan()
        self.assertTrue(first['changed'])
        self.assertEqual(first['api_calls'],0)
        self.assertEqual(first['candidates'][0]['option']['quantity'],60)
        self.assertFalse(self.a.scan()['changed'])
        self.assertEqual(len(self.a.history()),1)
        self.assertEqual(self.g.fingerprint(),before)
    def test_state_transition(self):
        self.staff()
        self.a.scan()
        self.g.m.buy_stock('lab_supplies',60,10000,'stock')
        self.assertTrue(self.a.scan()['changed'])
        self.assertEqual(self.a.history()[0]['candidates'][0]['option']['command']['action'],'start')
        self.g.m.start_project('research_specimen',30,500000,3,2)
        self.assertTrue(self.a.scan()['changed'])
        self.assertEqual(self.a.history()[0]['candidates'],[])
        self.g.m.advance(30)
        self.assertTrue(self.a.scan()['changed'])
        self.assertEqual(self.a.history()[0]['candidates'][0]['option']['quantity'],270)
        self.assertEqual(len(self.a.history()),4)
    def test_world_isolation(self):
        self.staff()
        self.a.scan()
        other=Autonomy(CommandGateway(self.s,create_scenario(self.s,'other')))
        self.assertEqual(other.history(),[])
        self.assertFalse(other.scan()['changed'])
    def test_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'test.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'restart')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                self.assertTrue(Autonomy(g).scan()['changed'])
            finally:
                s.close()
            s=WorldStore(path)
            try:
                a=Autonomy(CommandGateway(s,wid))
                self.assertFalse(a.scan()['changed'])
                self.assertEqual(len(a.history()),1)
            finally:
                s.close()
    def test_head_change(self):
        self.staff()
        self.a.scan()
        self.g.m.hire('hammond',0,'h')
        self.g.m.appoint('hammond','dept_research')
        self.assertTrue(self.a.scan()['changed'])
        self.assertEqual(self.a.history()[0]['candidates'][0]['head_id'],'hammond')
