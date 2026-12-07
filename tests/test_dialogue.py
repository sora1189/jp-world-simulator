import unittest
import json
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dialogue import converse, speaker_context, validate_reply
from jp_core.ai import OfflineParser
from jp_core.reporting import render

class DialogueTest(unittest.TestCase):
    def setUp(self):
        s=WorldStore(':memory:')
        self.addCleanup(s.close)
        self.g=CommandGateway(s,create_scenario(s,'test'))
    def test_finance_regression(self):
        raw=OfflineParser().parse('研究の進捗と会社の財務状況を報告してください。',self.g.context())
        result=self.g.propose(raw)
        self.assertEqual(set(result['result']),{'research','finance'})
        self.assertIn('$10,000,000.00',render(result))
    def test_unemployed_refused(self):
        with self.assertRaises(ValueError):
            speaker_context(self.g,'wu')
    def test_player_refused(self):
        with self.assertRaises(ValueError):
            speaker_context(self.g,'player')
    def test_dialogue_read_only(self):
        class Mock:
            def generate(self,text,context,system,validator):
                raw=json.dumps({'reply':'研究の準備を提案します。'})
                validator(raw)
                return raw
        before=self.g.fingerprint()
        self.assertIn('提案',converse(self.g,Mock(),'advisor','今後の方針は？')['reply'])
        self.assertEqual(before,self.g.fingerprint())
        self.assertFalse(self.g.pending)
    def test_invalid_reply(self):
        for raw in ('{"reply":"ok","action":"advance"}','{"reply":1}','{"reply":""}','{"reply":"a","reply":"b"}'):
            with self.assertRaises(ValueError):
                validate_reply(raw)
    def test_human_readable_context(self):
        context=speaker_context(self.g,'advisor')['company']
        self.assertIn('$10,000,000.00',context)
        self.assertNotIn('cash_cents',context)
        self.assertNotIn('lab_supplies',context)
        self.assertIn('標本調査',context)
    def test_stale_dialogue_discarded(self):
        g=self.g
        class Mock:
            def generate(self,text,context,system,validator):
                g.approve(g.propose('{"action":"buy_stock","args":{"resource":"lab_supplies","quantity":1}}')['token'])
                return '{"reply":"古い情報です。"}'
        with self.assertRaisesRegex(ValueError,'世界状態が変化'):
            converse(g,Mock(),'advisor','状況は？')
