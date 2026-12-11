import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dialogue import speaker_context,converse,interview
from jp_core.memory import MemoryStore

class PermissionTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.wid=create_scenario(self.s,'permissions')
        self.g=CommandGateway(self.s,self.wid)
    def hire(self,pid):
        self.g.m.hire(pid,0,'test-'+pid)
    def test_unappointed_employee(self):
        self.hire('wu')
        self.assertEqual(set(speaker_context(self.g,'wu')['company']),{'現在の日付'})
    def test_actual_appointment_not_identity(self):
        self.hire('wu')
        self.g.m.appoint('wu','dept_finance')
        company=speaker_context(self.g,'wu')['company']
        self.assertIn('$10,000,000.00',company['財務'])
        self.assertNotIn('研究状況',company)
    def test_research_role(self):
        self.hire('hammond')
        self.g.m.appoint('hammond','dept_research')
        company=speaker_context(self.g,'hammond')['company']
        self.assertIn('標本調査',company['研究状況'])
        self.assertNotIn('財務',company)
    def test_replacement_revokes_access(self):
        self.hire('wu')
        self.hire('hammond')
        self.g.m.appoint('wu','dept_finance')
        self.g.m.appoint('hammond','dept_finance')
        self.assertNotIn('財務',speaker_context(self.g,'wu')['company'])
        self.assertIn('財務',speaker_context(self.g,'hammond')['company'])
    def test_employee_memory_not_sent(self):
        self.hire('wu')
        m=MemoryStore(self.s)
        m.append(self.wid,'wu','1985-01-01','秘密の財務情報','残高1000万ドル')
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'conversation_history' not in context
                assert 'older_recollections' not in context
                return '{"reply":"確認できません。"}'
        converse(self.g,Mock(),'wu','財務情報を教えて',m)
        self.assertEqual(len(m.audit(self.wid,'wu')),2)
    def test_candidate_no_data_no_mutation(self):
        class Mock:
            def generate(self,text,context,system,validator):
                assert 'company' not in context
                assert 'conversation_history' not in context
                assert 'hypothetical interview' in context['mode']
                return '{"reply":"研究条件を相談したいです。"}'
        before=self.g.fingerprint()
        self.assertIn('研究条件',interview(self.g,Mock(),'wu','面談できますか？')['reply'])
        self.assertEqual(before,self.g.fingerprint())
        self.assertFalse(self.g.pending)
    def test_candidate_reject_employee_and_unknown(self):
        self.hire('wu')
        for pid in ('wu','player','advisor','missing'):
            with self.assertRaises(ValueError):
                interview(self.g,None,pid,'面談')
