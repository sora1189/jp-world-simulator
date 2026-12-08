import unittest
import json
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.negotiation import Negotiation
from jp_core.meetings import meeting,followup

class NegotiationHistoryTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'history'))
        self.n=Negotiation(self.g)
    def counter(self,speaker='nedry',salary=6000000,amount=8500000):
        class Mock:
            def generate(self,*args):
                return json.dumps({'decision':'counter','reply':'年収の対案','counter_salary_cents':amount})
        return self.n.propose(Mock(),speaker,salary,0,'staff')
    def test_persisted_counter_acceptance(self):
        before=self.g.fingerprint()
        self.counter()
        self.assertEqual(before,self.g.fingerprint())
        n=Negotiation(CommandGateway(self.s,self.g.m.world_id))
        preview=n.counter_preview('nedry')
        self.assertEqual(preview['salary_cents'],8500000)
        self.assertEqual(n.approve_counter(preview)['staff_count'],13)
        self.assertEqual(self.g.m.snapshot()[1]['nedry']['state']['annual_salary_cents'],8500000)
        with self.assertRaises(ValueError): n.approve_counter(preview)
    def test_history_is_candidate_and_world_scoped(self):
        self.counter()
        self.assertEqual(self.n.history('wu'),[])
        other=Negotiation(CommandGateway(self.s,create_scenario(self.s,'other')))
        self.assertEqual(other.history('nedry'),[])
    def test_history_context(self):
        self.counter()
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['previous_negotiations'][0]['response']['counter_salary_cents']==8500000
                assert 'company' not in context
                return '{"decision":"accept","reply":"承諾します。","counter_salary_cents":null}'
        self.n.propose(Mock(),'nedry',8500000,0,'staff')
        self.assertEqual(len(self.n.history('nedry')),2)
        self.assertEqual(self.n.approve()['status'],'hired')
    def test_superseded_counter(self):
        self.counter()
        preview=self.n.counter_preview('nedry')
        self.counter(salary=7000000,amount=9000000)
        with self.assertRaises(ValueError): self.n.approve_counter(preview)
        self.assertEqual(self.n.counter_preview('nedry')['salary_cents'],9000000)
    def test_stale_counter(self):
        self.counter()
        preview=self.n.counter_preview('nedry')
        self.g.m.hire('wu',0,'hire-wu')
        with self.assertRaises(ValueError): self.n.approve_counter(preview)
        self.assertEqual(self.g.m.snapshot()[1]['nedry']['state']['employment'],'unknown')
    def test_same_salary_counter_rejected(self):
        with self.assertRaises(ValueError): self.counter(amount=6000000)
        self.assertEqual(self.n.history('nedry'),[])
    def test_superseded_acceptance(self):
        class Mock:
            def generate(self,*args):
                return '{"decision":"accept","reply":"承諾","counter_salary_cents":null}'
        self.n.propose(Mock(),'nedry',6000000,0,'staff')
        other=Negotiation(self.g)
        other.propose(Mock(),'nedry',7000000,0,'staff')
        with self.assertRaises(ValueError): self.n.approve()
        self.assertEqual(other.approve()['status'],'hired')
    def test_meeting_grounding(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.hire('muldoon',0,'muldoon')
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['shared_world_facts']['InGenの現存恐竜数']==0
                assert 'If dinosaur count is zero' in system
                return '{"stance":"conditional","reply":"将来の安全対策が必要です。"}'
        initial=meeting(self.g,Mock(),['wu','muldoon'],'agenda')
        followup(self.g,Mock(),initial,'shared')
