"""07-06 integrated named-staff daily internal work tests (no Gemini)."""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.staff_operations import StaffOperations
from jp_core.work_allocation import WorkAllocation


class Model:
    def generate(self, question, context, system, validator):
        obj={'choice':context['available_plans'][0]['id'],
             'reason':'内部検討の準備', 'steps':['研究条件の検討', '内部手順の整理']}
        raw=json.dumps(obj,ensure_ascii=False)
        validator(raw)
        return raw


class TestStaffOperations(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'operations'))
        self.ops=StaffOperations(self.g)
        self.scheduler=OrganizationScheduler(self.g)

    def setup_research(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        p=DepartmentPlans(self.g).propose(Model(),'dept_research')['plan']
        return p

    def setup_work(self, level=1):
        p=self.setup_research()
        self.ops.enroll('wu','dept_research','analysis',level)
        self.scheduler.set_enabled(True)
        return p

    def test_default_off_and_enrollment_does_not_work(self):
        self.setup_research()
        self.ops.enroll('wu','dept_research','analysis',1)
        self.g.m.advance(7)
        self.assertEqual(self.ops.tasks(),[])
        self.assertFalse(self.scheduler.status()['enabled'])
        self.assertEqual(len(self.ops.roster()),1)

    def test_named_employee_starts_and_progresses_one_day_at_a_time(self):
        self.setup_work()
        self.g.m.advance(1)
        tasks=self.ops.tasks()
        self.assertEqual(len(tasks),1)
        t=tasks[0]
        self.assertEqual(t['person_id'],'wu')
        self.assertEqual(t['status'],'running')
        self.assertEqual(t['progress_units'],0)
        self.assertEqual(t['required_units'],4)
        self.assertEqual(t['work_type'],'internal_plan_documentation')
        self.assertFalse(t['external_work_executed'])
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['progress_units'],1)
        self.assertEqual(self.ops.tasks()[0]['percent'],25)

    def test_completion_creates_second_task_not_same_day(self):
        self.setup_work()
        self.g.m.advance(5)
        tasks=self.ops.tasks()
        self.assertEqual(len(tasks),1)
        self.assertEqual(tasks[0]['status'],'completed')
        self.assertEqual(tasks[0]['percent'],100)
        self.assertEqual(tasks[0]['finished_date'],'1985-01-06')
        self.g.m.advance(1)
        tasks=self.ops.tasks()
        self.assertEqual(len(tasks),2)
        self.assertEqual(sum(t['status']=='running' for t in tasks),1)
        self.assertEqual(sum(t['status']=='completed' for t in tasks),1)

    def test_skill_rating_changes_duration_without_extra_cash(self):
        low=CommandGateway(self.s,create_scenario(self.s,'slow'))
        high=CommandGateway(self.s,create_scenario(self.s,'fast'))
        for g,ref,skill in ((low,'low',1),(high,'high',5)):
            g.m.hire('wu',0,ref)
            g.m.appoint('wu','dept_research')
            DepartmentPlans(g).propose(Model(),'dept_research')
            StaffOperations(g).enroll('wu','dept_research','analysis',skill)
            OrganizationScheduler(g).set_enabled(True)
        low.m.advance(3)
        high.m.advance(3)
        self.assertEqual(StaffOperations(low).tasks()[0]['status'],'running')
        self.assertEqual(StaffOperations(high).tasks()[0]['status'],'completed')
        self.assertEqual(low.context()['cash_cents'],high.context()['cash_cents'])
        self.assertEqual(low.context()['inventory'],high.context()['inventory'])

    def test_only_real_active_employee_can_enroll(self):
        self.setup_research()
        for pid in ('player','nedry','unknown'):
            with self.assertRaises(ValueError):
                self.ops.enroll(pid,'dept_research','analysis',2)
        for scope in ('ingen','missing',None):
            with self.assertRaises(ValueError):
                self.ops.enroll('wu',scope,'analysis',2)
        for skill in ('money','',None):
            with self.assertRaises(ValueError):
                self.ops.enroll('wu','dept_research',skill,2)
        for level in (0,6,True,1.5,'3'):
            with self.assertRaises(ValueError):
                self.ops.enroll('wu','dept_research','analysis',level)

    def test_duplicate_enroll_and_reassignment_requires_release(self):
        self.setup_research()
        self.assertEqual(self.ops.enroll('wu','dept_research','analysis',3)['status'],'enrolled')
        self.assertEqual(self.ops.enroll('wu','dept_research','analysis',3)['status'],'unchanged')
        with self.assertRaises(ValueError):
            self.ops.enroll('wu','dept_research','technical',3)
        self.assertEqual(self.ops.release('wu')['status'],'released')
        self.assertEqual(self.ops.enroll('wu','dept_research','technical',3)['status'],'enrolled')
        self.assertEqual(len(self.ops.roster()),1)

    def test_running_task_blocks_release_and_explicit_cancel_unblocks(self):
        plan=self.setup_work()
        self.g.m.advance(1)
        with self.assertRaises(ValueError):
            self.ops.release('wu')
        result=self.ops.cancel_task(plan['plan_id'],'step-1')
        self.assertEqual(result['status'],'cancelled')
        self.assertEqual(self.ops.release('wu')['status'],'released')
        self.assertEqual(self.ops.tasks()[0]['status'],'cancelled')
        with self.assertRaises(ValueError):
            self.ops.cancel_task(plan['plan_id'],'step-1')

    def test_head_change_cancels_work_on_next_day(self):
        self.setup_work()
        self.g.m.advance(1)
        self.g.m.hire('hammond',0,'hammond')
        self.g.m.appoint('hammond','dept_research')
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['status'],'cancelled')
        self.assertEqual(len(self.ops.tasks()),1)
        self.assertFalse(self.ops.roster()[0]['active'] if self.ops.roster()[0]['person_id']=='hammond' else False)

    def test_no_plan_no_task_even_with_enrolled_worker(self):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
        self.ops.enroll('wu','dept_research','analysis',2)
        self.scheduler.set_enabled(True)
        self.g.m.advance(8)
        self.assertEqual(self.ops.tasks(),[])

    def test_tick_idempotence_within_game_day(self):
        self.setup_work()
        self.g.m.advance(2)
        before=self.ops.tasks()
        event_count=len(self.s.get_events(self.g.m.world_id))
        self.assertEqual(self.ops.tick()['status'],'unchanged')
        self.assertEqual(self.ops.tasks(),before)
        self.assertEqual(len(self.s.get_events(self.g.m.world_id)),event_count)

    def test_rejected_capacity_double_occupancy_and_world_isolation(self):
        self.setup_work()
        self.g.m.advance(1)
        self.assertEqual(sum(t['status']=='running' for t in self.ops.tasks()),1)
        self.assertEqual(sum(x['busy'] for x in self.ops.roster()),1)
        self.assertFalse(StaffOperations(CommandGateway(self.s,create_scenario(self.s,'other'))).roster())

    def test_pause_resume_by_scheduler_off(self):
        self.setup_work()
        self.g.m.advance(2)
        progress=self.ops.tasks()[0]['progress_units']
        self.scheduler.set_enabled(False)
        self.g.m.advance(5)
        self.assertEqual(self.ops.tasks()[0]['progress_units'],progress)
        self.scheduler.set_enabled(True)
        self.g.m.advance(1)
        self.assertGreater(self.ops.tasks()[0]['progress_units'],progress)

    def test_sqlite_reload_preserves_running_assignment_and_progress(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'work.db')
            store=WorldStore(path)
            try:
                world=create_scenario(store,'persist')
                other=create_scenario(store,'isolated')
                g=CommandGateway(store,world)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(Model(),'dept_research')
                StaffOperations(g).enroll('wu','dept_research','analysis',2)
                OrganizationScheduler(g).set_enabled(True)
                g.m.advance(2)
                before=StaffOperations(g).tasks()
            finally:
                store.close()
            store=WorldStore(path)
            try:
                g=CommandGateway(store,world)
                self.assertEqual(StaffOperations(g).tasks(),before)
                self.assertEqual(StaffOperations(CommandGateway(store,other)).tasks(),[])
                self.assertEqual(StaffOperations(CommandGateway(store,other)).roster(),[])
                g.m.advance(1)
                self.assertGreater(StaffOperations(g).tasks()[0]['progress_units'],
                                   before[0]['progress_units'])
            finally:
                store.close()

    def test_invalid_filters_and_task_id(self):
        plan=self.setup_work()
        for scope in ('ingen','other',1):
            with self.assertRaises(ValueError):self.ops.tasks(scope)
            with self.assertRaises(ValueError):self.ops.roster(scope)
        for count in (0,101,True,'20'):
            with self.assertRaises(ValueError):self.ops.tasks(limit=count)
        for ids in ((None,'step-1'),('x',1),('','step-1')):
            with self.assertRaises(ValueError):self.ops.cancel_task(*ids)
        self.assertEqual(self.ops.tasks(),[])

    def test_completed_internal_work_reporting_and_acknowledgement(self):
        plan=self.setup_work(level=5)
        self.g.m.advance(3)
        report=self.ops.completed_reports()
        self.assertEqual(len(report),1)
        self.assertEqual(report[0]['status'],'completed')
        self.assertFalse(report[0]['research_project_completed'])
        self.assertTrue(any(x['category']=='internal_staff_work_report'
                            for x in self.scheduler.inbox()['items']))
        res=self.ops.acknowledge(plan['plan_id'],'step-1')
        self.assertEqual(res['status'],'reviewed')
        self.assertFalse(res['external_work_executed'])
        self.assertFalse(self.ops.completed_reports())
        self.assertFalse(any(x['category']=='internal_staff_work_report'
                             for x in self.scheduler.inbox()['items']))
        with self.assertRaises(ValueError):
            self.ops.acknowledge(plan['plan_id'],'step-1')

    def test_does_not_complete_research_or_buy_stock(self):
        self.setup_work(level=5)
        old=self.g.m.snapshot()[1]
        money=self.g.context()['cash_cents']
        self.g.m.advance(3)
        new=self.g.m.snapshot()[1]
        self.assertEqual(old['research_specimen']['state']['status'],
                         new['research_specimen']['state']['status'])
        self.assertEqual(old['research_sequence']['state']['status'],
                         new['research_sequence']['state']['status'])
        self.assertEqual(old['ingen']['state'].get('inventory', {}),
                         new['ingen']['state'].get('inventory', {}))
        self.assertLess(self.g.context()['cash_cents'],money)  # Existing payroll only.
        self.assertEqual(len(self.ops.completed_reports()),1)

    def test_prefer_matching_skill_over_unmatched_higher_level(self):
        self.setup_research()
        self.g.m.hire('hammond',0,'hammond')
        self.ops.enroll('wu','dept_research','technical',5)
        self.ops.enroll('hammond','dept_research','analysis',1)
        self.scheduler.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['person_id'],'hammond')
        self.assertEqual(self.ops.tasks()[0]['skill'],'analysis')

    def test_unmatched_skill_can_help_but_uses_baseline_rate(self):
        self.setup_research()
        self.ops.enroll('wu','dept_research','technical',5)
        self.scheduler.set_enabled(True)
        self.g.m.advance(3)
        task=self.ops.tasks()[0]
        self.assertEqual(task['status'],'running')
        self.assertEqual(task['progress_units'],2)
        self.assertEqual(task['skill'],'analysis')

    def test_legacy_candidate_view_reflects_real_internal_staff_capacity(self):
        self.setup_work(level=2)
        roster=WorkAllocation(self.g).options('dept_research')['candidates']
        wu=next(x for x in roster if x['person_id']=='wu')
        self.assertEqual(wu['department_membership'],'dept_research')
        self.assertEqual(wu['capacity'],'available')
        self.g.m.advance(1)
        roster=WorkAllocation(self.g).options('dept_research')['candidates']
        wu=next(x for x in roster if x['person_id']=='wu')
        self.assertEqual(wu['capacity'],'busy')

    def test_explicit_membership_excludes_cross_department_candidates(self):
        self.setup_research()
        self.g.m.hire('hammond',0,'hammond')
        self.ops.enroll('hammond','dept_research','analysis',2)
        finance=WorkAllocation(self.g).options('dept_finance')['candidates']
        self.assertNotIn('hammond',[x['person_id'] for x in finance])
        own=WorkAllocation(self.g).options('dept_research')['candidates']
        self.assertEqual(next(x for x in own if x['person_id']=='hammond')['department_membership'],
                         'dept_research')
