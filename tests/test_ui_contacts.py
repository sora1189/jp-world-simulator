"""Phase 09-02 contacts and offline conversation safeguards (no Gemini API)."""
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.ui_contacts import directory,authorized_speaker,recent_history,chat
from jp_core.ui_control_room import page_html
from jp_core.organization_memory import access_scope
from jp_core.memory import MemoryStore
from run_dashboard import make_handler


class FakeReadOnlyDialogue:
    last_model='test-offline-stub'
    def generate(self,question,context,system,validator):
        return '{"reply":"確認しました。これは会話だけです。"}'


class ControlRoomTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'control room')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m

    def hire(self):
        self.m.hire('wu',0,'hire-wu')
    def change(self,eid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[eid]
            e['state'].update(kw)
            self.m.save(e)
    def head(self):
        self.hire()
        self.change('dept_research',status='active',head_id='wu')
    def case(self,speaker):
        return authorized_speaker(self.g,speaker)

    def test_nublar_main(self):
        self.assertEqual(directory(self.g)['site_id'],'nublar')
    def test_advisor_is_virtual(self):
        self.assertFalse(directory(self.g)['desk']['is_real_employee'])
    def test_advisor_available(self):
        self.assertTrue(self.case('advisor')['contactable'])
    def test_default_no_invented_head(self):
        self.assertFalse(any(x['contactable'] for x in directory(self.g)['departments']))
    def test_unemployed_person_listed_as_candidate(self):
        self.assertIn('wu',[x['speaker_id'] for x in directory(self.g)['candidates']])
    def test_candidate_not_chattable(self):
        with self.assertRaises(ValueError):self.case('wu')
    def test_employee_hired_contactable(self):
        self.hire()
        self.assertEqual(self.case('wu')['speaker_id'],'wu')
    def test_employee_without_head_not_called_head(self):
        self.hire()
        self.assertFalse(directory(self.g)['people'][0]['is_department_head'])
    def test_hired_person_no_longer_candidate(self):
        self.hire()
        self.assertNotIn('wu',[x['speaker_id'] for x in directory(self.g)['candidates']])
    def test_appointment_head_shown(self):
        self.head()
        d=next(x for x in directory(self.g)['departments']
               if x['department_id']=='dept_research')
        self.assertTrue(d['contactable'])
        self.assertEqual(d['speaker_id'],'wu')
    def test_inactive_department_has_no_head(self):
        self.head()
        self.change('dept_research',status='preparing')
        d=next(x for x in directory(self.g)['departments']
               if x['department_id']=='dept_research')
        self.assertIsNone(d['speaker_id'])
        self.assertFalse(d['contactable'])
    def test_retired_employee_no_contact(self):
        self.hire()
        self.change('wu',employment='inactive')
        with self.assertRaises(ValueError):self.case('wu')
    def test_dead_employee_no_contact(self):
        self.hire()
        self.change('wu',alive=False)
        with self.assertRaises(ValueError):self.case('wu')
    def test_player_not_contactable(self):
        with self.assertRaises(ValueError):self.case('player')
    def test_sorna_no_map(self):
        self.assertFalse(directory(self.g)['site_b']['map_available'])
    def test_sorna_remote_not_fabricated(self):
        self.assertFalse(directory(self.g)['site_b']['contactable'])
    def test_directory_readonly(self):
        before=self.m.conn.total_changes
        self.assertTrue(directory(self.g)['read_only'])
        self.assertEqual(self.m.conn.total_changes,before)
    def test_history_empty_readonly(self):
        before=self.m.conn.total_changes
        self.assertEqual(recent_history(self.g,'advisor')['messages'],[])
        self.assertEqual(self.m.conn.total_changes,before)
    def test_history_scope(self):
        self.head()
        memory=MemoryStore(self.st)
        memory.append(self.wid,'wu',self.g.context()['date'],
                      '研究について','研究報告です',access_scope=access_scope(self.g,'wu'))
        rows=recent_history(self.g,'wu')['messages']
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1]['text'],'研究報告です')
    def test_role_change_hides_old_history(self):
        self.head()
        memory=MemoryStore(self.st)
        memory.append(self.wid,'wu',self.g.context()['date'],
                      '研究について','研究報告です',access_scope=access_scope(self.g,'wu'))
        self.change('dept_research',status='preparing')
        self.assertEqual(recent_history(self.g,'wu')['messages'],[])
    def test_other_world_history_isolation(self):
        memory=MemoryStore(self.st)
        memory.append(self.wid,'advisor',self.g.context()['date'],'確認','ここだけ')
        second=CommandGateway(self.st,create_scenario(self.st,'elsewhere'))
        self.assertEqual(recent_history(second,'advisor')['messages'],[])
    def test_invalid_history_speaker(self):
        with self.assertRaises(ValueError):recent_history(self.g,'wu')
    def test_no_chat_without_gemini(self):
        with self.assertRaises(ValueError):chat(self.g,None,'advisor','こんにちは')
    def test_chat_rejects_candidate(self):
        with self.assertRaises(ValueError):chat(self.g,FakeReadOnlyDialogue(),'wu','こんにちは')
    def test_chat_text_validation(self):
        with self.assertRaises(ValueError):chat(self.g,FakeReadOnlyDialogue(),'advisor',' ')
    def test_fake_chat_does_not_change_world(self):
        before=self.g.fingerprint()
        result=chat(self.g,FakeReadOnlyDialogue(),'advisor','こんにちは')
        self.assertIn('会話だけ',result['reply'])
        self.assertEqual(before,self.g.fingerprint())
    def test_fake_chat_memory_records(self):
        memory=MemoryStore(self.st)
        chat(self.g,FakeReadOnlyDialogue(),'advisor','こんにちは',memory)
        self.assertEqual(len(recent_history(self.g,'advisor')['messages']),2)
    def test_chat_requires_current_employee(self):
        self.hire()
        self.change('wu',alive=False)
        with self.assertRaises(ValueError):
            chat(self.g,FakeReadOnlyDialogue(),'wu','報告して')
    def test_control_room_html(self):
        self.assertIn('CENTRAL CONTROL ROOM',page_html())
    def test_html_escapes_with_textcontent(self):
        self.assertIn('textContent',page_html())
    def test_html_contains_individual_chat(self):
        self.assertIn('chat-form',page_html())
    def test_html_has_sorna_without_map(self):
        self.assertIn('ソルナ',page_html())
        self.assertNotIn('site_b_map',page_html())
    def test_handler_endpoints(self):
        Handler=make_handler(self.g)
        self.assertTrue(hasattr(Handler,'do_GET'))
        self.assertTrue(hasattr(Handler,'do_POST'))
