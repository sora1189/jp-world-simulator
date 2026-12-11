import unittest
import json
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.negotiation import Negotiation,validate_response
from jp_core.meetings import meeting,followup

class Mock:
    def __init__(self,decision='accept',counter=None):
        self.decision=decision
        self.counter=counter
    def generate(self,text,context,system,validator):
        assert 'company' not in context
        raw=json.dumps({'decision':self.decision,'reply':'条件への回答','counter_salary_cents':self.counter})
        validator(raw)
        return raw

class NegotiationTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'negotiation'))
        self.n=Negotiation(self.g)
    def test_accept_and_payroll(self):
        before=self.g.fingerprint()
        self.n.propose(Mock(),'wu',12000000,1000000,'dept_research')
        self.assertEqual(before,self.g.fingerprint())
        result=self.n.approve()
        self.assertEqual(result['staff_count'],13)
        self.assertEqual(self.g.context()['cash_cents'],999000000)
        self.assertEqual(self.g.m.snapshot()[1]['dept_research']['state']['head_id'],'wu')
        self.g.m.advance(31)
        payroll=sum(e['payload']['payroll_cents'] for e in self.s.get_events(self.g.m.world_id) if e['event_type']=='daily_accounting')
        self.assertEqual(payroll,7000000)
        with self.assertRaises(ValueError): self.n.approve()
    def test_reject_counter_cancel(self):
        before=self.g.fingerprint()
        for model in (Mock('reject'),Mock('counter',15000000)):
            self.n.propose(model,'nedry',12000000,0,'staff')
            with self.assertRaises(ValueError): self.n.approve()
        self.n.propose(Mock(),'nedry',12000000,0,'staff')
        self.n.cancel()
        with self.assertRaises(ValueError): self.n.approve()
        self.assertEqual(before,self.g.fingerprint())
    def test_stale_and_occupied_role(self):
        self.n.propose(Mock(),'wu',12000000,0,'dept_research')
        self.g.m.hire('hammond',0,'test')
        self.g.m.appoint('hammond','dept_research')
        with self.assertRaises(ValueError): self.n.approve()
        with self.assertRaises(ValueError): self.n.propose(Mock(),'wu',12000000,0,'dept_research')
        self.assertEqual(self.g.m.snapshot()[1]['wu']['state']['employment'],'unknown')
    def test_invalid_response(self):
        for obj in ({'decision':'accept','reply':'yes','counter_salary_cents':1},{'decision':'counter','reply':'yes','counter_salary_cents':True},{'decision':'hire','reply':'yes','counter_salary_cents':None}):
            with self.assertRaises(ValueError): validate_response(json.dumps(obj))
    def test_bad_offer(self):
        for salary,bonus,role in [(0,0,'staff'),(100000, -1,'staff'),(100000,0,'dept_care')]:
            with self.assertRaises(ValueError): self.n.propose(Mock(),'wu',salary,bonus,role)
    def test_followup_rounds(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.hire('hammond',0,'hammond')
        class Initial:
            def generate(self,*args): return '{"stance":"support","reply":"private response"}'
        initial=meeting(self.g,Initial(),['wu','hammond'],'agenda')
        class Next:
            def generate(self,text,context,system,validator):
                assert context['shared_discussion']=='approved summary'
                assert 'private response' not in str(context)
                return '{"stance":"conditional","reply":"revised"}'
        before=self.g.fingerprint()
        second=followup(self.g,Next(),initial,'approved summary')
        self.assertEqual(second['round'],2)
        third=followup(self.g,Next(),second,'approved summary')
        self.assertEqual(third['round'],3)
        with self.assertRaises(ValueError): followup(self.g,Next(),third,'approved summary')
        self.assertEqual(before,self.g.fingerprint())
