import json
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.duties import Duties
from jp_core.organization_memory import propose_note,approve_note

class Pick:
    def __init__(self,choice=None):
        self.choice=choice
        self.calls=0
    def generate(self,text,context,system,validator):
        self.calls+=1
        assert '財務' not in context['company']
        assert 'cash_cents' not in str(context)
        choice=self.choice or context['available_options'][0]['id']
        raw=json.dumps({'choice':choice,'priority':'high','reason':'研究資材を確保するため'})
        validator(raw)
        return raw

class DutyTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'duties'))
        self.d=Duties(self.g)
    def staff(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
    def test_no_head_no_api(self):
        p=Pick()
        self.assertEqual(self.d.propose(p)['status'],'no_options')
        self.assertEqual(p.calls,0)
    def test_stock_then_start(self):
        self.staff()
        before=self.g.fingerprint()
        scan=self.d.scan()
        self.assertEqual(scan['options'][0]['quantity'],60)
        self.assertEqual(before,self.g.fingerprint())
        p=Pick()
        proposal=self.d.propose(p)
        self.assertEqual(p.calls,1)
        self.assertEqual(before,self.g.fingerprint())
        self.d.approve(proposal['proposal_id'])
        self.assertEqual(self.g.context()['inventory']['lab_supplies'],60)
        self.assertEqual(self.g.context()['cash_cents'],999400000)
        proposal=self.d.propose(Pick())
        self.assertEqual(proposal['option']['command']['action'],'start')
        self.d.approve(proposal['proposal_id'])
        self.assertEqual(self.g.m.snapshot()[1]['research_specimen']['state']['status'],'running')
        self.assertEqual(self.d.scan()['options'],[])
    def test_reject_and_audit(self):
        self.staff()
        before=self.g.fingerprint()
        result=self.d.propose(Pick())
        self.d.reject()
        self.assertEqual(before,self.g.fingerprint())
        with self.assertRaises(ValueError): self.d.approve(result['proposal_id'])
        events=[e['event_type'] for e in self.s.get_events(self.g.m.world_id)]
        self.assertIn('department_proposal',events)
        self.assertIn('department_proposal_rejected',events)
    def test_stale_world_or_role(self):
        self.staff()
        p=self.d.propose(Pick())
        self.g.m.hire('hammond',0,'h')
        self.g.m.appoint('hammond','dept_research')
        with self.assertRaises(ValueError): self.d.approve(p['proposal_id'])
        self.assertEqual(self.d.scan()['head_id'],'hammond')
        self.assertEqual(self.g.context()['inventory'],{})
    def test_policy_change(self):
        self.staff()
        p=self.d.propose(Pick())
        approve_note(self.g,propose_note(self.g,'dept_research','新方針'))
        with self.assertRaises(ValueError): self.d.approve(p['proposal_id'])
    def test_unknown_ai_action(self):
        self.staff()
        before=self.g.fingerprint()
        with self.assertRaises(ValueError): self.d.propose(Pick('appoint'))
        self.assertEqual(before,self.g.fingerprint())
        self.assertIsNone(self.d.pending)
    def test_no_recommendation(self):
        self.staff()
        before=self.g.fingerprint()
        self.assertEqual(self.d.propose(Pick('none'))['status'],'no_recommendation')
        self.assertEqual(before,self.g.fingerprint())
        self.assertIsNone(self.d.pending)
    def test_running_shortage(self):
        self.staff()
        self.g.m.start_project('research_specimen',30,500000,3,2)
        self.assertEqual(self.d.scan()['options'][0]['quantity'],60)
        self.assertEqual(self.d.scan()['options'][0]['command']['action'],'buy_stock')
    def test_replay_and_world_scope(self):
        self.staff()
        p=self.d.propose(Pick())
        other=Duties(CommandGateway(self.s,create_scenario(self.s,'other')))
        with self.assertRaises(ValueError): other.approve(p['proposal_id'])
        self.d.approve(p['proposal_id'])
        with self.assertRaises(ValueError): self.d.approve(p['proposal_id'])
