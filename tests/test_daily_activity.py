import json
import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.activity_queue import ActivityQueue

class DailyActivityTest(unittest.TestCase):
    def make_world(self):
        s=WorldStore(':memory:')
        self.addCleanup(s.close)
        g=CommandGateway(s,create_scenario(s,'daily'))
        g.m.hire('wu',0,'wu')
        g.m.appoint('wu','dept_research')
        q=ActivityQueue(g)
        q.tick()
        return s,g,q
    def advance(self,g,days):
        p=g.propose(json.dumps({'action':'advance','args':{'days':days}}))
        return g.approve(p['token'])
    def test_bulk_equals_single_days(self):
        s,a,qa=self.make_world()
        t,b,qb=self.make_world()
        self.advance(a,28)
        for _ in range(28):
            self.advance(b,1)
        self.assertEqual(a.context(),b.context())
        self.assertEqual(qa.list(),qb.list())
        def transitions(store,g):
            return [e for e in store.get_events(g.m.world_id) if e['event_type']=='activity_transition']
        events=transitions(s,a)
        self.assertEqual(events,transitions(t,b))
        self.assertEqual([e['game_date'] for e in events],['1985-01-08','1985-01-15','1985-01-22','1985-01-29'])
        self.assertEqual(sum(x['status']=='review_required' for x in qa.list()),1)
    def test_atomic_rollback(self):
        s,g,q=self.make_world()
        before=g.fingerprint()
        tasks=q.list()
        events=s.get_events(g.m.world_id)
        original=ActivityQueue.tick
        def fail_after_tick(instance):
            result=original(instance)
            if instance.g.context()['date']=='1985-01-08':
                raise ValueError('test failure')
            return result
        with patch.object(ActivityQueue,'tick',fail_after_tick):
            with self.assertRaises(ValueError):
                self.advance(g,10)
        self.assertEqual(g.fingerprint(),before)
        self.assertEqual(q.list(),tasks)
        self.assertEqual(s.get_events(g.m.world_id),events)
    def test_blocked_day_does_not_fire(self):
        s,g,q=self.make_world()
        self.advance(g,6)
        g.m.start_project('research_specimen',30,500000,3,2)
        result=self.advance(g,7)
        self.assertEqual(result['result']['advanced_days'],0)
        self.assertEqual(g.context()['date'],'1985-01-07')
        self.assertEqual(q.list()[0]['status'],'pending')
    def test_completion_day_observes_unlocked_research(self):
        s,g,q=self.make_world()
        g.m.buy_stock('lab_supplies',14,10000,'stock')
        g.m.start_project('research_specimen',7,500000,3,2)
        result=self.advance(g,30)
        self.assertEqual(result['result']['advanced_days'],7)
        report=next(x for x in q.list() if x['status']=='review_required')
        self.assertEqual(report['details']['observed_date'],'1985-01-08')
        self.assertEqual(report['details']['candidates'][0]['option']['id'],'stock_research_ancient_dna')
