import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.relationships import inspect,proposal,approve,DEFAULT
from jp_core.dialogue import converse, speaker_context

class RelationshipTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.wid=create_scenario(self.s,'relations')
        self.g=CommandGateway(self.s,self.wid)
        self.g.m.hire('wu',0,'test-wu')
        self.g.m.hire('hammond',0,'test-hammond')
    def test_direction_and_defaults(self):
        before=self.g.fingerprint()
        self.assertEqual(inspect(self.g,'wu','hammond')['scores'],DEFAULT)
        self.assertFalse(inspect(self.g,'wu','hammond')['recorded'])
        self.assertEqual(before,self.g.fingerprint())
        req=proposal(self.g,'wu','hammond','support')
        self.assertEqual(before,self.g.fingerprint())
        approve(self.g,req)
        self.assertEqual(inspect(self.g,'wu','hammond')['scores']['trust'],60)
        self.assertEqual(inspect(self.g,'hammond','wu')['scores'],DEFAULT)
    def test_world_scope(self):
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        other.m.hire('wu',0,'test-wu')
        approve(self.g,proposal(self.g,'wu','player','recognize'))
        self.assertEqual(inspect(other,'wu','player')['scores'],DEFAULT)
    def test_bounds_and_audit(self):
        for _ in range(20):
            approve(self.g,proposal(self.g,'wu','player','support'))
        value=inspect(self.g,'wu','player')['scores']
        self.assertEqual(value['trust'],100)
        self.assertEqual(value['satisfaction'],100)
        self.assertEqual(value['conflict'],0)
        events=[e for e in self.s.get_events(self.wid) if e['event_type']=='relationship_changed']
        self.assertEqual(len(events),5)
        self.assertEqual(events[-1]['payload']['after'],value)
    def test_stale_and_tampered(self):
        req=proposal(self.g,'wu','player','support')
        req['after']['trust']=99
        with self.assertRaises(ValueError): approve(self.g,req)
        req=proposal(self.g,'wu','player','support')
        approve(self.g,proposal(self.g,'wu','player','recognize'))
        with self.assertRaises(ValueError): approve(self.g,req)
    def test_invalid_pair_and_action(self):
        for a,b in [('wu','wu'),('wu','nedry'),('advisor','wu'),('wu','missing')]:
            with self.assertRaises(ValueError): inspect(self.g,a,b)
        with self.assertRaises(ValueError): proposal(self.g,'wu','player','unknown')
    def test_private_dialogue_context(self):
        approve(self.g,proposal(self.g,'wu','player','support'))
        approve(self.g,proposal(self.g,'hammond','player','disagreement'))
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['relationship']['指標']['信頼']==60
                assert 'relationships' not in context
                return '{"reply":"協力します。"}'
        before=self.g.fingerprint()
        converse(self.g,Mock(),'wu','方針は？')
        self.assertEqual(before,self.g.fingerprint())
        self.assertNotIn('relationship',speaker_context(self.g,'advisor'))
