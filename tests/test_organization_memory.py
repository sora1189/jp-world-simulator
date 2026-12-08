import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.dialogue import converse
from jp_core.organization_memory import access_scope,propose_note,approve_note,recall_notes

class OrganizationMemoryTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.wid=create_scenario(self.s,'org memory')
        self.g=CommandGateway(self.s,self.wid)
        self.m=MemoryStore(self.s)
        for pid in ('wu','hammond','nedry'):
            self.g.m.hire(pid,0,'hire-'+pid)
        self.g.m.appoint('wu','dept_research')
        self.g.m.appoint('nedry','dept_finance')
    def note(self,scope,body):
        return approve_note(self.g,propose_note(self.g,scope,body))
    def test_department_and_company_scope(self):
        self.note('ingen','全社共通方針')
        self.note('dept_research','研究専用記録')
        self.note('dept_finance','財務専用記録')
        self.assertEqual({x['note'] for x in recall_notes(self.g,'wu')},{'全社共通方針','研究専用記録'})
        self.assertEqual({x['note'] for x in recall_notes(self.g,'nedry')},{'全社共通方針','財務専用記録'})
        self.assertEqual(len(recall_notes(self.g,'advisor')),3)
    def test_successor_inherits_notes_not_private_memory(self):
        self.note('dept_research','研究引継ぎ')
        self.m.append(self.wid,'wu','1985-01-01','私的な約束','私的回答',access_scope=access_scope(self.g,'wu'))
        self.g.m.appoint('hammond','dept_research')
        self.assertEqual(recall_notes(self.g,'hammond')[0]['note'],'研究引継ぎ')
        self.assertEqual(recall_notes(self.g,'wu'),[])
        self.assertEqual(self.m.recent(self.wid,'hammond',access_scope=access_scope(self.g,'hammond')),[])
        self.assertEqual(self.m.recent(self.wid,'wu',access_scope=access_scope(self.g,'wu')),[])
    def test_legacy_and_scope_filtered(self):
        scope=access_scope(self.g,'wu')
        for label,tag in [('旧式記憶',None),('財務記憶','["dept_finance"]'),('研究記憶',scope)]:
            self.m.append(self.wid,'wu','1985-01-01',label,'回答',access_scope=tag)
        self.assertEqual([x['question'] for x in self.m.recent(self.wid,'wu',access_scope=scope)],['研究記憶'])
        self.assertEqual([x['question'] for x in self.m.search(self.wid,'wu','記憶',exclude_recent=0,access_scope=scope)],['研究記憶'])
        self.assertEqual(len(self.m.audit(self.wid,'wu')),3)
    def test_dialogue_scoped_recall(self):
        self.note('dept_research','琥珀計画')
        self.note('dept_finance','琥珀秘密予算')
        class First:
            def generate(self,*args):
                return '{"reply":"琥珀について相談しましょう。"}'
        converse(self.g,First(),'wu','琥珀の研究について覚えて',self.m)
        class Second:
            def generate(self,text,context,system,validator):
                assert context['conversation_history'][0]['question']=='琥珀の研究について覚えて'
                assert [x['note'] for x in context['organization_notes']]==['琥珀計画']
                return '{"reply":"覚えています。"}'
        before=self.g.fingerprint()
        converse(self.g,Second(),'wu','琥珀について',self.m)
        self.assertEqual(before,self.g.fingerprint())
    def test_world_and_date_scope(self):
        self.note('ingen','共通方針')
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        self.assertEqual(recall_notes(other,'advisor'),[])
        with self.s.connection:
            self.s.connection.execute("UPDATE events SET game_date='1990-01-01' WHERE world_id=? AND event_type='organization_note'",(self.wid,))
        self.assertEqual(recall_notes(self.g,'advisor'),[])
    def test_note_validation_and_replay(self):
        for scope in ('wu','missing','dept_care'):
            with self.assertRaises(ValueError): propose_note(self.g,scope,'記録')
        with self.assertRaises(ValueError): propose_note(self.g,'ingen','')
        req=propose_note(self.g,'ingen','記録')
        self.assertEqual(recall_notes(self.g,'advisor'),[])
        approve_note(self.g,req)
        with self.assertRaises(ValueError): approve_note(self.g,req)
    def test_no_memory_no_notes(self):
        self.note('ingen','共通方針')
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'organization_notes' not in context
                assert 'conversation_history' not in context
                return '{"reply":"了解しました。"}'
        converse(self.g,Mock(),'wu','共通方針')
