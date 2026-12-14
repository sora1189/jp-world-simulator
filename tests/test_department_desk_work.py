"""Weekly bounded department desk drafting; no simulated project work."""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.department_desk_work import DepartmentDeskWork
from jp_core.organization_scheduler import OrganizationScheduler


class FixedModel:
    def generate(self, question, context, system, validator):
        raw = json.dumps({
            'choice':context['available_plans'][0]['id'],
            'reason':'研究を計画する',
            'steps':['必要資料を整理する','研究条件を検討する','関係者向けの概要を作る'],
        },ensure_ascii=False)
        validator(raw)
        return raw


class DepartmentDeskWorkTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'desk'))
        self.d=DepartmentDeskWork(self.g)
        self.scheduler=OrganizationScheduler(self.g)

    def prepare(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
        self.plan=DepartmentPlans(self.g).propose(FixedModel(),'dept_research')['plan']
        self.scheduler.set_enabled(True)

    def test_disabled_does_not_generate_drafts(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
        DepartmentPlans(self.g).propose(FixedModel(),'dept_research')
        self.g.m.advance(8)
        self.assertEqual(self.d.list(),[])
        self.assertEqual(self.scheduler.history(),[])

    def test_first_week_one_draft_only(self):
        self.prepare()
        self.assertEqual(self.g.m.advance(7)['advanced_days'],7)
        rows=self.d.list('dept_research')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['step_id'],'step-1')
        self.assertEqual(rows[0]['state'],'draft_prepared')
        self.assertFalse(rows[0]['details']['work_completed'])
        self.assertFalse(rows[0]['details']['action_executed'])
        self.assertEqual(rows[0]['details']['api_calls'],0)
        hist=self.scheduler.history()
        self.assertEqual(hist[0]['desk_drafts_prepared'][0]['step_id'],'step-1')

    def test_one_step_per_week_and_no_duplicates(self):
        self.prepare()
        self.g.m.advance(7)
        self.scheduler.tick()
        self.d.tick()
        self.assertEqual(len(self.d.list()),1)
        self.g.m.advance(7)
        self.assertEqual({r['step_id'] for r in self.d.list()}, {'step-1','step-2'})
        self.g.m.advance(7)
        self.assertEqual({r['step_id'] for r in self.d.list()}, {'step-1','step-2','step-3'})
        self.g.m.advance(7)
        self.assertEqual(len(self.d.list()),3)

    def test_acknowledge_removes_only_review_notification(self):
        self.prepare()
        self.g.m.advance(7)
        ref=self.plan['plan_id']
        inbox=self.scheduler.inbox()['items']
        self.assertTrue(any(i['category']=='department_draft_review' for i in inbox))
        response=self.d.acknowledge(ref,'step-1')
        self.assertEqual(response['status'],'reviewed')
        self.assertFalse(response['work_completed'])
        self.assertFalse(response['action_executed'])
        self.assertFalse(any(i['category']=='department_draft_review'
                             for i in self.scheduler.inbox()['items']))
        self.assertEqual(self.d.list()[0]['state'],'reviewed')
        with self.assertRaises(ValueError): self.d.acknowledge(ref,'step-1')

    def test_head_change_cancels_draft_and_stops_progress(self):
        self.prepare()
        self.g.m.advance(7)
        self.g.m.hire('hammond',0,'hammond')
        self.g.m.appoint('hammond','dept_research')
        with self.assertRaises(ValueError):
            self.d.acknowledge(self.plan['plan_id'],'step-1')
        self.g.m.advance(7)
        rows=self.d.list()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['state'],'cancelled')
        self.assertEqual(len(self.scheduler.history()),2)
        self.assertEqual(self.scheduler.history()[0]['desk_drafts_cancelled'][0]['step_id'],'step-1')

    def test_scope_validation_and_no_explicit_work_authority(self):
        self.prepare()
        for invalid in ('ingen','unknown',1):
            with self.assertRaises(ValueError):self.d.list(invalid)
        for invalid in (0,101,True,'1'):
            with self.assertRaises(ValueError):self.d.list(limit=invalid)
        self.g.m.advance(7)
        with self.assertRaises(ValueError):
            self.d.acknowledge(self.plan['plan_id'],'step-55')
        self.assertFalse(self.g.pending)

    def test_world_isolation_and_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            db=str(Path(temp)/'desk.db')
            s=WorldStore(db)
            try:
                world=create_scenario(s,'first')
                other=create_scenario(s,'other')
                g=CommandGateway(s,world)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(FixedModel(),'dept_research')
                OrganizationScheduler(g).set_enabled(True)
                g.m.advance(7)
                self.assertEqual(DepartmentDeskWork(CommandGateway(s,other)).list(),[])
            finally:
                s.close()
            s=WorldStore(db)
            try:
                rows=DepartmentDeskWork(CommandGateway(s,world)).list()
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]['step_id'],'step-1')
                self.assertEqual(DepartmentDeskWork(CommandGateway(s,other)).list(),[])
            finally:
                s.close()

    def test_draft_cycle_has_no_extra_cash_or_inventory_changes(self):
        # Compare otherwise identical disposable worlds with and without
        # the weekly scheduler, including normal payroll.
        first=CommandGateway(self.s,create_scenario(self.s,'baseline'))
        second=CommandGateway(self.s,create_scenario(self.s,'enabled'))
        for g,ref in ((first,'a'),(second,'b')):
            g.m.hire('wu',0,ref)
            g.m.appoint('wu','dept_research')
            DepartmentPlans(g).propose(FixedModel(),'dept_research')
        OrganizationScheduler(second).set_enabled(True)
        first.m.advance(7)
        second.m.advance(7)
        a,b=first.context(),second.context()
        self.assertEqual(a['cash_cents'],b['cash_cents'])
        self.assertEqual(a['inventory'],b['inventory'])
        self.assertEqual(a['staff_count'],b['staff_count'])
        self.assertEqual(len(DepartmentDeskWork(second).list()),1)
