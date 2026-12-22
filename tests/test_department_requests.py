import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.department_requests import DepartmentRequests


class Model:
    def generate(self, question, context, system, validator):
        return json.dumps({
            'choice':context['available_plans'][0]['id'],
            'reason':'研究を進めるため',
            'steps':['資材の調達条件を確認する', '調達予定を整理する'],
        }, ensure_ascii=False)


class DepartmentRequestsTest(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g=CommandGateway(self.store,create_scenario(self.store,'requests'))
        self.requests=DepartmentRequests(self.g)

    def hire(self, person, department=None):
        self.g.m.hire(person,0,'hire-'+person)
        if department:
            self.g.m.appoint(person,department)

    def source(self):
        self.hire('wu','dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_research')

    def target(self):
        self.hire('hammond','dept_finance')

    def test_no_valid_source_plan_rejected(self):
        self.hire('wu','dept_research')
        with self.assertRaises(ValueError):
            self.requests.preview('dept_research','dept_finance','step-1')

    def test_valid_request_preview_no_execution_or_data_leak(self):
        self.source()
        before=self.g.fingerprint()
        draft=self.requests.preview('dept_research','dept_finance','step-1')
        self.assertEqual(draft['source_head_id'],'wu')
        self.assertEqual(draft['delivery'],'awaiting_head')
        self.assertEqual(draft['request_kind'],'information_and_coordination')
        self.assertFalse(draft['action_executed'])
        self.assertNotIn('command',str(draft))
        self.assertNotIn('cash_cents',str(draft))
        self.assertEqual(before,self.g.fingerprint())

    def test_send_to_active_unstaffed_department_and_later_accept(self):
        self.source()
        draft=self.requests.preview('dept_research','dept_finance','step-1')
        before=self.g.fingerprint()
        sent=self.requests.send(draft)
        self.assertEqual(sent['status'],'pending')
        self.assertEqual(sent['delivery'],'awaiting_head')
        self.assertEqual(before,self.g.fingerprint())
        with self.assertRaises(ValueError):
            self.requests.respond(sent['request_id'],'accept')
        self.target()
        reply=self.requests.respond(sent['request_id'],'accept')
        self.assertEqual(reply['status'],'accepted')
        self.assertEqual(reply['recipient_head_id'],'hammond')
        self.assertFalse(reply['action_executed'])
        rows=self.requests.list('dept_finance')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['status'],'accepted')

    def test_staffed_target_and_decline(self):
        self.source()
        self.target()
        draft=self.requests.preview('dept_research','dept_finance','step-2')
        self.assertEqual(draft['delivery'],'ready')
        sent=self.requests.send(draft)
        reply=self.requests.respond(sent['request_id'],'decline')
        self.assertEqual(reply['status'],'declined')
        with self.assertRaises(ValueError):
            self.requests.respond(sent['request_id'],'accept')

    def test_repeat_does_not_duplicate_and_no_automatic_work(self):
        self.source()
        draft=self.requests.preview('dept_research','dept_finance','step-1')
        first=self.requests.send(draft)
        self.assertEqual(self.requests.send(draft),{
            'status':'unchanged','request_id':first['request_id'],
            'action_executed':False})
        self.assertEqual(len(self.requests.list()),1)
        self.assertFalse(self.g.pending)

    def test_source_plan_change_invalidates_pending(self):
        from jp_core.organization_memory import propose_note, approve_note
        self.source()
        self.target()
        sent=self.requests.send(self.requests.preview('dept_research','dept_finance','step-1'))
        approve_note(self.g,propose_note(self.g,'dept_research','研究条件を再確認する'))
        response=self.requests.respond(sent['request_id'],'accept')
        self.assertEqual(response['status'],'stale')
        self.assertFalse(response['action_executed'])

    def test_source_head_replacement_revokes_old_request(self):
        self.source()
        self.target()
        sent=self.requests.send(self.requests.preview('dept_research','dept_finance','step-1'))
        self.hire('nedry')
        self.g.m.appoint('nedry','dept_research')
        self.assertEqual(self.requests.respond(sent['request_id'],'accept')['status'],'stale')

    def test_invalid_scopes_tasks_and_decisions(self):
        self.source()
        for src,target,task in (
                ('ingen','dept_finance','step-1'),
                ('dept_research','dept_research','step-1'),
                ('dept_research','dept_security','step-1'),
                ('dept_research','missing','step-1'),
                ('dept_research','dept_finance','step-9'),
                ('dept_research','dept_finance','step-01'),
                ('dept_research','dept_finance','abc')):
            with self.assertRaises(ValueError):
                self.requests.preview(src,target,task)
        sent=self.requests.send(self.requests.preview('dept_research','dept_finance','step-1'))
        for val in ('approved','',True,1):
            with self.assertRaises(ValueError):
                self.requests.respond(sent['request_id'],val)

    def test_preview_tampering_and_revalidation(self):
        self.source()
        draft=self.requests.preview('dept_research','dept_finance','step-1')
        draft['task_title']='偽造'
        with self.assertRaises(ValueError):
            self.requests.send(draft)
        self.assertEqual(self.requests.list(),[])

    def test_target_head_change_between_preview_and_send(self):
        self.source()
        draft=self.requests.preview('dept_research','dept_finance','step-1')
        self.target()
        with self.assertRaises(ValueError):
            self.requests.send(draft)

    def test_scope_and_limit_and_world_isolation(self):
        self.source()
        sent=self.requests.send(self.requests.preview('dept_research','dept_finance','step-1'))
        self.assertEqual(len(self.requests.list('dept_research')),1)
        self.assertEqual(len(self.requests.list('dept_finance')),1)
        self.assertEqual(self.requests.list('dept_admin'),[])
        for bad in ('ingen','missing'):
            with self.assertRaises(ValueError):
                self.requests.list(bad)
        for bad in (0,101,True,'1'):
            with self.assertRaises(ValueError):
                self.requests.list(limit=bad)
        other=DepartmentRequests(CommandGateway(self.store,create_scenario(self.store,'other')))
        self.assertEqual(other.list(),[])
        self.assertEqual(self.requests.list()[0]['request_id'],sent['request_id'])

    def test_persistence_and_date_only_does_not_expire(self):
        with tempfile.TemporaryDirectory() as temp:
            path=str(Path(temp)/'save.db')
            store=WorldStore(path)
            try:
                wid=create_scenario(store,'saved')
                g=CommandGateway(store,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(Model(),'dept_research')
                service=DepartmentRequests(g)
                sent=service.send(service.preview('dept_research','dept_finance','step-1'))
                g.m.advance(1)
                self.assertEqual(service.list()[0]['status'],'pending')
            finally:
                store.close()
            store=WorldStore(path)
            try:
                g=CommandGateway(store,wid)
                g.m.hire('hammond',0,'hammond')
                g.m.appoint('hammond','dept_finance')
                service=DepartmentRequests(g)
                self.assertEqual(service.respond(sent['request_id'],'accept')['status'],'accepted')
                self.assertEqual(service.list()[0]['status'],'accepted')
            finally:
                store.close()
