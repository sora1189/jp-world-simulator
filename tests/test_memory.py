import unittest
import tempfile
import json
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.memory import MemoryStore
from jp_core.dialogue import converse

class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'world.db'
        self.s=WorldStore(self.path)
        self.addCleanup(lambda:self.s.close())
        self.a=create_scenario(self.s,'A')
        self.b=create_scenario(self.s,'B')
        self.m=MemoryStore(self.s)
    def put(self,question='test',speaker='advisor',world=None):
        self.m.append(world or self.a,speaker,'1985-01-01',question,'reply')
    def test_persistent(self):
        self.put('remember me')
        self.s.close()
        self.s=WorldStore(self.path)
        self.assertEqual(MemoryStore(self.s).recent(self.a,'advisor')[0]['question'],'remember me')
    def test_scope(self):
        self.put('A')
        self.put('B',world=self.b)
        self.put('Wu',speaker='wu')
        self.assertEqual([x['question'] for x in self.m.recent(self.a,'advisor')],['A'])
        self.assertEqual([x['question'] for x in self.m.recent(self.b,'advisor')],['B'])
        self.assertEqual([x['question'] for x in self.m.recent(self.a,'wu')],['Wu'])
    def test_bounds(self):
        for i in range(8): self.put(str(i))
        self.assertEqual([x['question'] for x in self.m.recent(self.a,'advisor')],list(map(str,range(2,8))))
        self.assertEqual(self.m.recent(self.a,'advisor',max_bytes=1),[])
    def test_conversation(self):
        self.put('Phoenix')
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['conversation_history'][0]['question']=='Phoenix'
                return '{"reply":"フェニックス計画"}'
        before=g.fingerprint()
        converse(g,Mock(),'advisor','名前は？',self.m)
        self.assertEqual(g.fingerprint(),before)
        self.assertEqual(len(self.m.recent(self.a,'advisor')),2)
    def test_failed_turn_not_saved(self):
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,*args):
                return '{"reply":1}'
        with self.assertRaises(ValueError):
            converse(g,Mock(),'advisor','question',self.m)
        self.assertEqual(self.m.recent(self.a,'advisor'),[])
    def test_no_memory(self):
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'conversation_history' not in context
                return '{"reply":"hello"}'
        converse(g,Mock(),'advisor','hello')
        self.assertEqual(self.m.recent(self.a,'advisor'),[])

    def test_long_term_recall(self):
        self.put('フェニックス計画を覚えて')
        for i in range(7): self.put('こんにちは'+str(i))
        self.assertFalse(any('フェニックス' in x['question'] for x in self.m.recent(self.a,'advisor')))
        found=self.m.search(self.a,'advisor','フェニックス計画')
        self.assertEqual(found[0]['question'],'フェニックス計画を覚えて')
        self.assertEqual(found[0]['importance'],3)
    def test_search_scope(self):
        self.put('秘密の研究計画',world=self.b)
        self.put('秘密の研究計画',speaker='wu')
        self.assertEqual(self.m.search(self.a,'advisor','秘密の研究計画',exclude_recent=0),[])
    def test_search_budget(self):
        self.put('研究計画')
        self.assertEqual(self.m.search(self.a,'advisor','研究計画',max_bytes=2,exclude_recent=0),[])
    def test_rank_importance(self):
        self.put('研究計画を覚えて')
        self.put('研究計画')
        result=self.m.search(self.a,'advisor','研究計画',exclude_recent=0)
        self.assertEqual(result[0]['importance'],3)
    def test_older_recollections_in_prompt(self):
        self.put('フェニックス計画')
        for i in range(7): self.put('こんにちは'+str(i))
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['older_recollections'][0]['question']=='フェニックス計画'
                return '{"reply":"フェニックス計画です"}'
        converse(g,Mock(),'advisor','フェニックス計画は？',self.m)

    def test_invalidation_preserves_audit(self):
        self.put('誤った研究計画')
        mid=self.m.recent(self.a,'advisor')[0]['id']
        self.m.invalidate(self.a,'advisor',mid,'計画名の誤り')
        self.assertEqual(self.m.recent(self.a,'advisor'),[])
        self.assertEqual(self.m.search(self.a,'advisor','研究計画',exclude_recent=0),[])
        row=self.m.audit(self.a,'advisor')[0]
        self.assertEqual(row['invalidated'],1)
        self.assertEqual(row['correction'],'計画名の誤り')
        self.assertEqual(row['question'],'誤った研究計画')
    def test_invalidation_scope(self):
        self.put('他世界の記憶',world=self.b)
        mid=self.m.recent(self.b,'advisor')[0]['id']
        with self.assertRaises(ValueError):
            self.m.invalidate(self.a,'advisor',mid,'訂正')
        with self.assertRaises(ValueError):
            self.m.invalidate(self.b,'wu',mid,'訂正')
        self.assertEqual(len(self.m.recent(self.b,'advisor')),1)
    def test_future_memory_excluded(self):
        self.put('未来の研究計画')
        with self.s.connection:
            self.s.connection.execute("UPDATE dialogue_memory SET game_date='1993-01-01' WHERE world_id=?",(self.a,))
        self.assertEqual(self.m.recent(self.a,'advisor'),[])
        self.assertEqual(self.m.search(self.a,'advisor','研究計画',exclude_recent=0),[])
    def test_context_no_duplicates(self):
        for i in range(10): self.put('研究計画 '+str(i))
        recent,older=self.m.context_records(self.a,'advisor','研究計画')
        self.assertEqual(len(recent),6)
        self.assertEqual(len(older),4)
        self.assertFalse({x['id'] for x in recent}&{x['id'] for x in older})
    def test_invalidated_not_in_prompt(self):
        self.put('誤った研究計画')
        mid=self.m.recent(self.a,'advisor')[0]['id']
        self.m.invalidate(self.a,'advisor',mid,'誤り')
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,text,context,system,validator):
                assert context['conversation_history']==[]
                assert context['older_recollections']==[]
                return '{"reply":"確認できません。"}'
        converse(g,Mock(),'advisor','研究計画は？',self.m)

    def test_specific_plan_search(self):
        self.put('フェニックス計画')
        self.put('ドラゴン計画')
        rows=self.m.search(self.a,'advisor','ドラゴン計画',exclude_recent=0)
        self.assertEqual([x['question'] for x in rows],['ドラゴン計画'])
    def test_duplicate_content_retrieval(self):
        self.put('ドラゴン計画')
        self.put('ドラゴン計画')
        self.assertEqual(len(self.m.audit(self.a,'advisor')),2)
        self.assertEqual(len(self.m.recent(self.a,'advisor')),1)
        self.assertEqual(len(self.m.search(self.a,'advisor','ドラゴン計画',exclude_recent=0)),1)
    def test_casual_context(self):
        self.put('研究計画')
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'company' not in context
                assert 'conversation_history' not in context
                assert 'older_recollections' not in context
                assert 'official_event_history' not in context
                return '{"reply":"元気です。"}'
        converse(g,Mock(),'advisor','元気ですか？',self.m)

    def test_full_archive_index(self):
        self.put('琥珀の原始標本')
        with self.s.connection:
            self.s.connection.executemany(
                "INSERT INTO dialogue_memory(world_id,speaker_id,game_date,question,reply) VALUES(?,?,?,?,?)",
                ((self.a,'advisor','1985-01-01',f'通常記録 {i}','reply') for i in range(2100)))
        self.assertEqual(self.m.search(self.a,'advisor','琥珀の原始標本')[0]['question'],'琥珀の原始標本')
    def test_legacy_index_backfill(self):
        self.put('旧式の琥珀記録')
        with self.s.connection:
            for trigger in ('memory_index_insert','memory_index_update'):
                self.s.connection.execute('DROP TRIGGER '+trigger)
            self.s.connection.execute('DROP TABLE memory_term')
            self.s.connection.execute('DROP TABLE memory_index_state')
        self.m=MemoryStore(self.s)
        self.assertEqual(self.m.search(self.a,'advisor','旧式の琥珀記録',exclude_recent=0)[0]['question'],'旧式の琥珀記録')
        self.m=MemoryStore(self.s)
        self.assertEqual(len(self.m.search(self.a,'advisor','旧式の琥珀記録',exclude_recent=0)),1)
    def test_index_updates_and_cascade(self):
        self.put('古い固有名称')
        mid=self.m.recent(self.a,'advisor')[0]['id']
        with self.s.connection:
            self.s.connection.execute('UPDATE dialogue_memory SET question=? WHERE id=?',('新規の琥珀標本',mid))
        self.assertEqual(self.m.search(self.a,'advisor','古い固有名称',exclude_recent=0),[])
        self.assertTrue(self.m.search(self.a,'advisor','新規の琥珀標本',exclude_recent=0))
        with self.s.connection:
            self.s.connection.execute('DELETE FROM worlds WHERE world_id=?',(self.a,))
        self.assertEqual(self.s.connection.execute('SELECT COUNT(*) FROM memory_term WHERE memory_id=?',(mid,)).fetchone()[0],0)

    def test_optional_dialogue_profile(self):
        g=CommandGateway(self.s,self.a)
        class Mock:
            def generate(self,*args):
                return '{"reply":"元気です。"}'
        profile={}
        converse(g,Mock(),'advisor','元気ですか？',self.m,profile)
        self.assertEqual(set(profile),{'context_ms','model_ms','validation_save_ms'})
        self.assertTrue(all(v>=0 for v in profile.values()))
