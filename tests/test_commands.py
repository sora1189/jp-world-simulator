import json
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway, validate
from jp_core.ai import OfflineParser


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.w = create_scenario(self.store, 'A')
        self.g = CommandGateway(self.store, self.w)
        self.parser = OfflineParser()

    def tearDown(self):
        self.store.close()

    def proposal(self, text):
        return self.g.propose(self.parser.parse(text, self.g.context()))

    def test_query_and_unsupported(self):
        before = self.g.fingerprint()
        self.assertEqual(self.proposal('資金状況を確認')['status'], 'report')
        self.assertEqual(self.proposal('資金を増やして')['status'], 'unsupported')
        self.assertEqual(before, self.g.fingerprint())

    def test_strict_schema(self):
        for raw in ('{"action":"receipt","args":{}}', '{"action":"advance","args":{"days":true}}',
                    '{"action":"advance","args":{"days":366}}', '{"action":"advance","args":{"days":1,"cash":99}}',
                    '{"action":"query","action":"advance","args":{"days":1}}', '[]', 'not json'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate(raw)

    def test_approval_once_and_cancel(self):
        before = self.g.fingerprint()
        p = self.proposal('1週間進めて')
        self.assertEqual(before, self.g.fingerprint())
        self.g.reject(p['token'])
        with self.assertRaises(ValueError): self.g.approve(p['token'])
        p = self.proposal('1週間進めて')
        result = self.g.approve(p['token'])
        self.assertEqual(result['date'], '1985-01-08')
        with self.assertRaises(ValueError): self.g.approve(p['token'])

    def test_stale_and_isolation(self):
        p = self.proposal('1日進めて')
        other = create_scenario(self.store, 'B')
        self.g.m.receipt(1000, 'test', 'equity')
        with self.assertRaises(ValueError): self.g.approve(p['token'])
        self.assertEqual(self.store.get_world(other)['current_date'], '1985-01-01')

    def test_research_workflow(self):
        for text in ('研究用資材を60個購入して','標本調査を開始して','2か月進めて'):
            result = self.g.approve(self.proposal(text)['token'])
        self.assertEqual(result['result']['advanced_days'],30)
        self.assertEqual(result['result']['stop_reason'],'project_completed')
        self.assertEqual(self.g.context()['inventory']['lab_supplies'],0)
        self.assertEqual(self.g.m.snapshot()[1]['tech_specimen']['state']['status'],'available')

    def test_rejected_prerequisite_atomic(self):
        p = self.proposal('古代DNA研究を開始して')
        before = self.g.fingerprint()
        with self.assertRaises(ValueError): self.g.approve(p['token'])
        self.assertEqual(before, self.g.fingerprint())
        self.assertEqual(len(self.store.get_events(self.w)),1)

    def test_no_authority(self):
        p = self.g.m.snapshot()[1]['player']
        p['state']['alive'] = False
        with self.g.m.transaction(): self.g.m.save(p)
        with self.assertRaises(ValueError): self.g.context()
