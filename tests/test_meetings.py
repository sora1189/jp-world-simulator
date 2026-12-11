import unittest
import json
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.meetings import meeting,validate_opinion,record_minutes
from jp_core.organization_memory import propose_note,approve_note,recall_notes

class MeetingTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'meeting'))
    def staff(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.hire('hammond',0,'hammond')
        self.g.m.appoint('wu','dept_research')
        self.g.m.appoint('hammond','dept_finance')
    def test_preparing_note(self):
        approve_note(self.g,propose_note(self.g,'dept_research','準備中の研究方針'))
        self.assertEqual(recall_notes(self.g,'advisor')[0]['note'],'準備中の研究方針')
        self.g.m.hire('wu',0,'wu')
        self.assertEqual(recall_notes(self.g,'wu'),[])
        self.g.m.appoint('wu','dept_research')
        self.assertEqual(recall_notes(self.g,'wu')[0]['note'],'準備中の研究方針')
    def test_independent_opinions(self):
        self.staff()
        calls=[]
        class Mock:
            def generate(self,text,context,system,validator):
                calls.append(context)
                return json.dumps({'stance':'conditional','reply':'固有の意見'})
        before=self.g.fingerprint()
        count=len(self.s.get_events(self.g.m.world_id))
        result=meeting(self.g,Mock(),['hammond','wu'],'研究の方針')
        self.assertEqual(len(result['opinions']),2)
        self.assertIn('財務',calls[0]['company'])
        self.assertNotIn('財務',calls[1]['company'])
        self.assertNotIn('固有の意見',str(calls[1]))
        self.assertEqual(before,self.g.fingerprint())
        self.assertEqual(count,len(self.s.get_events(self.g.m.world_id)))
    def test_invalid_participants(self):
        self.staff()
        for speakers in (['wu'],['wu','wu'],['wu','nedry'],['wu','advisor']):
            with self.assertRaises(ValueError): meeting(self.g,None,speakers,'議題')
    def test_invalid_opinion(self):
        for raw in ('{"stance":"yes","reply":"ok"}','{"stance":"support","reply":""}','{"stance":"support","reply":"ok","action":"hire"}'):
            with self.assertRaises(ValueError): validate_opinion(raw)
    def test_minutes_explicit(self):
        self.staff()
        class Mock:
            def generate(self,*args): return '{"stance":"support","reply":"提案のみ"}'
        result=meeting(self.g,Mock(),['wu','hammond'],'議題')
        self.assertEqual(recall_notes(self.g,'advisor'),[])
        record_minutes(self.g,result,'dept_research','研究方針の検討を継続')
        self.assertEqual(recall_notes(self.g,'wu')[0]['note'],'研究方針の検討を継続')
        self.assertEqual(recall_notes(self.g,'hammond'),[])
    def test_stale_meeting(self):
        self.staff()
        g=self.g
        class Mock:
            def generate(self,*args):
                g.m.hire('nedry',0,'nedry')
                return '{"stance":"support","reply":"提案"}'
        with self.assertRaises(ValueError): meeting(g,Mock(),['wu','hammond'],'議題')
