import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.work_allocation import WorkAllocation, candidates


class Model:
    def generate(self, text, context, system, validator):
        return json.dumps({'choice':context['available_plans'][0]['id'],
                           'reason':'部門目標に必要', 'steps':['確認事項を整理する','部署内の課題を分析する']},
                          ensure_ascii=False)


class WorkAllocationTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'allocation'))
        self.w=WorkAllocation(self.g)

    def hire(self,p,dept=None):
        self.g.m.hire(p,0,'hire-'+p)
        if dept:
            self.g.m.appoint(p,dept)

    def setup_plan(self,head='wu'):
        self.hire(head,'dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_research')

    def test_no_plan_no_tasks(self):
        self.hire('wu','dept_research')
        info=self.w.options('dept_research')
        self.assertEqual(info['status'],'plan_required')
        self.assertEqual(info['tasks'],[])
        self.assertEqual(info['staff_capacity'],'unknown')

    def test_named_staff_only_and_unknown_capacity(self):
        self.setup_plan()
        self.hire('nedry')
        info=self.w.options('dept_research')
        self.assertEqual(info['status'],'planning')
        self.assertEqual(len(info['tasks']),2)
        self.assertEqual({x['person_id'] for x in info['candidates']},{'wu','nedry'})
        self.assertEqual({x['capacity'] for x in info['candidates']},{'unknown'})
        self.assertTrue(all(x['department_membership']=='not_recorded' for x in info['candidates']))
        self.assertEqual(info['candidates'][0]['role'],'candidate_only' if info['candidates'][0]['person_id']=='nedry' else 'current_head')

    def test_cross_head_and_nonemployees_excluded(self):
        self.setup_plan()
        self.hire('hammond','dept_finance')
        self.hire('nedry')
        roster=self.w.options('dept_research')['candidates']
        self.assertEqual({x['person_id'] for x in roster},{'wu','nedry'})
        with self.assertRaises(ValueError): self.w.preview('dept_research','step-1','hammond')
        with self.assertRaises(ValueError): self.w.preview('dept_research','step-1','player')

    def test_record_nonbinding_and_deduplicate(self):
        self.setup_plan()
        self.hire('nedry')
        preview=self.w.preview('dept_research','step-1','nedry')
        before=self.g.fingerprint()
        first=self.w.record(preview)
        self.assertEqual(first['status'],'discussion_recorded')
        self.assertFalse(first['action_executed'])
        second=self.w.record(preview)
        self.assertEqual(second['status'],'unchanged')
        self.assertEqual(first['record_id'],second['record_id'])
        self.assertEqual(len(self.w.history('dept_research')),1)
        self.assertEqual(before,self.g.fingerprint())
        self.assertFalse(self.g.pending)

    def test_role_is_responsibility_not_assignment(self):
        self.setup_plan()
        preview=self.w.preview('dept_research','step-1','wu')
        self.assertEqual(preview['role'],'responsible_head')
        self.assertEqual(preview['effect'],'discussion_only')
        self.assertEqual(preview['task']['status'],'proposed_only')
        self.assertEqual(self.w.history('dept_research'),[])

    def test_stale_when_new_plan_or_head(self):
        self.setup_plan()
        self.hire('nedry')
        preview=self.w.preview('dept_research','step-1','nedry')
        self.g.m.appoint('nedry','dept_research')
        self.assertEqual(self.w.options('dept_research')['status'],'plan_required')
        with self.assertRaises(ValueError): self.w.record(preview)

    def test_stale_when_roster_changes(self):
        self.setup_plan()
        preview=self.w.preview('dept_research','step-1','wu')
        self.hire('nedry')
        with self.assertRaises(ValueError): self.w.record(preview)

    def test_tampering_rejected(self):
        self.setup_plan()
        preview=self.w.preview('dept_research','step-1','wu')
        preview['task']['title']='偽造'
        with self.assertRaises(ValueError): self.w.record(preview)
        with self.assertRaises(ValueError): self.w.preview('dept_research','step-10','wu')
        with self.assertRaises(ValueError): self.w.preview('dept_research','step-1','missing')

    def test_world_and_history_validation(self):
        self.setup_plan()
        self.w.record(self.w.preview('dept_research','step-1','wu'))
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        self.assertEqual(WorkAllocation(other).history('dept_research'),[])
        for scope in ('ingen','bogus','wu'):
            with self.assertRaises(ValueError):self.w.options(scope)
        for limit in (0,101,True,'1'):
            with self.assertRaises(ValueError):self.w.history('dept_research',limit)

    def test_date_not_invalidating_preview(self):
        self.setup_plan()
        p=self.w.preview('dept_research','step-1','wu')
        self.g.m.advance(1)
        # The proposed work and named roster did not change just because time passed.
        self.assertEqual(self.w.record(p)['status'],'discussion_recorded')

    def test_reopen_persists_world_scoped_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'save.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'one')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(Model(),'dept_research')
                allocation=WorkAllocation(g)
                rid=allocation.record(allocation.preview('dept_research','step-1','wu'))['record_id']
            finally:
                s.close()
            s=WorldStore(path)
            try:
                self.assertEqual(WorkAllocation(CommandGateway(s,wid)).history('dept_research')[0]['record_id'],rid)
            finally:
                s.close()
