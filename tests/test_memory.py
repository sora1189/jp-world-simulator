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
