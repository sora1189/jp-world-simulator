import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.history import history
from jp_core.dialogue import converse

class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.w=create_scenario(self.s,'A')
        self.g=CommandGateway(self.s,self.w)
        self.m=MemoryStore(self.s)
    def buy(self):
        self.g.approve(self.g.propose('{"action":"buy_stock","args":{"resource":"lab_supplies","quantity":60}}')['token'])
    def test_history_from_existing_ledger(self):
        self.buy()
        before=self.g.fingerprint()
        rows=history(self.g,'研究用資材')
        self.assertIn('60個',rows[0]['summary'])
        self.assertIn('$-6,000.00',rows[0]['summary'])
        self.assertEqual(before,self.g.fingerprint())
    def test_world_scope(self):
        self.buy()
        other=CommandGateway(self.s,create_scenario(self.s,'B'))
        self.assertEqual(history(other,'研究用資材'),[])
    def test_date_range(self):
        self.buy()
        self.assertEqual(history(self.g,start='1985-02-01',end='1985-02-28'),[])
        self.assertTrue(history(self.g,start='1985-01-01',end='1985-01-01'))
        with self.assertRaises(ValueError):
            history(self.g,start='1985-02-01',end='1985-01-01')
    def test_conversation_not_official_event(self):
        self.m.append(self.w,'advisor','1985-01-01','フェニックス計画','承知しました')
        self.assertEqual(history(self.g,'フェニックス計画'),[])
    def test_history_budget(self):
        self.buy()
        self.assertEqual(history(self.g,max_bytes=2),[])
    def test_advisor_context(self):
        self.buy()
        class Mock:
            def generate(self,text,context,system,validator):
                assert any('60個' in x['summary'] for x in context['official_event_history'])
                return '{"reply":"購入履歴があります。"}'
        converse(self.g,Mock(),'advisor','研究用資材',self.m)
    def test_named_speaker_restricted(self):
        self.buy()
        self.g.m.hire('wu',0,'test-hire')
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'official_event_history' not in context
                return '{"reply":"研究について回答します。"}'
        converse(self.g,Mock(),'wu','研究用資材',self.m)
