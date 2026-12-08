import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.personality import personality
from jp_core.dialogue import speaker_context,converse

class PersonalityTest(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'test')
        self.g=CommandGateway(self.store,self.wid)
    def entity(self,pid):
        return next(x for x in self.store.get_entities(self.wid,'person') if x['entity_id']==pid)
    def test_five_distinct_profiles(self):
        profiles=[personality(self.entity(pid)) for pid in ('hammond','wu','muldoon','arnold','nedry')]
        self.assertEqual(len({x['definition']['style'] for x in profiles}),5)
        self.assertTrue(all(x['current_goals'] and x['definition']['expertise'] for x in profiles))
        self.assertTrue(all(x['provenance']['behavioral_design']=='game-original / provisional' for x in profiles))
    def test_profile_is_independent(self):
        e=self.entity('wu')
        p=personality(e)
        p['definition']['traits'].clear()
        self.assertTrue(personality(e)['definition']['traits'])
    def test_dynamic_goals_override(self):
        e=self.entity('wu')
        e['state']['personal_goals']=['新しい研究目標']
        self.assertEqual(personality(e)['current_goals'],['新しい研究目標'])
        self.assertNotEqual(personality(self.entity('wu'))['current_goals'],['新しい研究目標'])
        e['state']['personal_goals']='invalid'
        with self.assertRaises(ValueError): personality(e)
    def test_unemployed_remains_unavailable(self):
        for pid in ('hammond','wu','muldoon','arnold','nedry'):
            with self.assertRaises(ValueError): speaker_context(self.g,pid)
    def test_employed_character_context(self):
        self.g.m.hire('wu',0,'personality-test')
        context=speaker_context(self.g,'wu')
        self.assertIn('遺伝子研究',context['personality']['definition']['expertise'])
        self.assertNotIn('cash_cents',str(context))
        self.assertNotIn('$10,000,000',str(context))
        self.assertNotIn('personality',speaker_context(self.g,'advisor'))
    def test_character_dialogue_read_only(self):
        self.g.m.hire('muldoon',0,'personality-test')
        class Mock:
            def generate(self,text,context,system,validator):
                assert '安全' in context['personality']['definition']['values']
                assert 'future film events' in system
                return '{"reply":"安全管理を優先すべきです。"}'
        before=self.g.fingerprint()
        self.assertIn('安全',converse(self.g,Mock(),'muldoon','研究への意見は？')['reply'])
        self.assertEqual(before,self.g.fingerprint())
        self.assertFalse(self.g.pending)
