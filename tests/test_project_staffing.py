"""07-07 full headcount integration: research, facility, desk, named staff."""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.staff_operations import StaffOperations
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.project_staffing import assignments, capacity_report, project_report


class Model:
    def generate(self, question, context, system, validator):
        raw=json.dumps({'choice':context['available_plans'][0]['id'],
                        'reason':'研究組織の計画',
                        'steps':['条件調査','社内文書整理']},ensure_ascii=False)
        validator(raw)
        return raw


class ProjectStaffingTests(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'07-07'))
        self.ops=StaffOperations(self.g)

    def staff(self, level=5, skill='analysis'):
        self.g.m.hire('wu',0,'h-wu')
        self.g.m.appoint('wu','dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        self.ops.enroll('wu','dept_research',skill,level)

    def start(self, days=8, slots=2):
        return self.g.m.start_project('research_specimen',days,1000,slots)

    def test_legacy_anonymous_project_remains_supported(self):
        self.start(3,2)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['staff_slots'],2)
        self.assertEqual(report['anonymous_slots'],2)
        self.assertEqual(report['named_staff'],[])
        self.assertEqual(self.g.m.advance(3)['advanced_days'],3)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['status'],'completed')

    def test_named_researcher_reserved_and_roster_busy(self):
        self.staff()
        self.start()
        self.assertEqual([a['person_id'] for a in assignments(self.g.m)],['wu'])
        p=project_report(self.g,'research_specimen')[0]
        self.assertEqual(p['named_staff'],['wu'])
        self.assertEqual(p['anonymous_slots'],1)
        self.assertTrue(self.ops.roster()[0]['busy'])
        self.assertTrue(self.ops.roster()[0]['project_assigned'])
        with self.assertRaises(ValueError):
            self.ops.release('wu')

    def test_research_project_prevents_named_worker_desk_auto_assignment(self):
        self.staff()
        self.start()
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(2)
        self.assertEqual(self.ops.tasks(),[])
        self.assertEqual(self.ops.roster()[0]['project_assigned'],True)

    def test_busy_desk_worker_is_not_reserved_to_project(self):
        self.staff(level=1)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['status'],'running')
        self.start()
        self.assertEqual(assignments(self.g.m),[])
        self.assertEqual(project_report(self.g,'research_specimen')[0]['anonymous_slots'],2)

    def test_global_capacity_rejects_project_when_desk_occupies_last_slot(self):
        self.staff(level=1)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(1)
        total=capacity_report(self.g)['employee_slots']
        with self.assertRaises(ValueError):
            self.start(slots=total)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['status'],'not_started')
        self.assertEqual(len(self.ops.tasks()),1)
        self.assertEqual(assignments(self.g.m),[])

    def test_full_project_capacity_prevents_new_desk_work(self):
        self.staff(level=1)
        total=capacity_report(self.g)['employee_slots']
        self.start(slots=total)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks(),[])
        report=capacity_report(self.g)
        self.assertEqual(report['free_slots'],0)
        self.assertFalse(report['overallocated'])

    def test_ongoing_project_does_not_double_reserve_same_named_employee(self):
        self.staff()
        self.start(days=8,slots=1)
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            es['nublar']['state']['land_rights']='leased'
            self.g.m.save(es['nublar'])
        self.g.m.start_project('power',3,1000,1)
        records=assignments(self.g.m)
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]['project_id'],'research_specimen')
        self.assertEqual(capacity_report(self.g)['project_slots'],2)

    def test_skill_bonus_advances_actual_project_progress(self):
        self.staff(level=5)
        self.start(days=6,slots=2)
        result=self.g.m.advance(5)
        self.assertEqual(result['stop_reason'],'project_completed')
        self.assertEqual(result['advanced_days'],5)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['status'],'completed')
        self.assertEqual(report['calendar_days'],5)
        self.assertEqual(report['effective_work_units'],6)
        self.assertEqual(report['progress'],100)
        self.assertEqual(assignments(self.g.m),[])
        self.assertEqual(self.g.m.snapshot()[1]['tech_specimen']['state']['status'],'available')
        events=self.s.get_events(self.g.m.world_id)
        self.assertEqual(sum(e['event_type']=='project_staff_skill_bonus' for e in events),1)

    def test_low_skill_named_worker_retains_original_duration(self):
        self.staff(level=2)
        self.start(days=6)
        self.assertEqual(self.g.m.advance(6)['advanced_days'],6)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['calendar_days'],6)

    def test_high_skill_wrong_specialty_does_not_accelerate(self):
        self.staff(level=5,skill='technical')
        self.start(days=6)
        self.assertEqual(self.g.m.advance(6)['advanced_days'],6)

    def test_worker_released_on_completion_available_for_internal_work(self):
        self.staff(level=5)
        self.start(days=6)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(5)
        self.assertEqual(assignments(self.g.m),[])
        self.assertFalse(self.ops.roster()[0]['project_assigned'])
        # Completion-day work is only scheduled with 0 units, not progressed.
        tasks=self.ops.tasks()
        self.assertLessEqual(len(tasks),1)
        if tasks:
            self.assertEqual(tasks[0]['progress_units'],0)

    def test_desk_work_does_not_spend_or_complete_research_without_start(self):
        self.staff(level=5)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(3)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['status'],'not_started')
        self.assertEqual(project_report(self.g,'research_specimen')[0]['named_staff'],[])
        self.assertEqual(self.g.m.snapshot()[1]['tech_specimen']['state']['status'],'unavailable')

    def test_other_world_isolation_and_save_reopen(self):
        with tempfile.TemporaryDirectory() as folder:
            path=str(Path(folder)/'staffed.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'first')
                other=create_scenario(s,'other')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                StaffOperations(g).enroll('wu','dept_research','analysis',5)
                g.m.start_project('research_specimen',8,1000,2)
                self.assertEqual(len(assignments(g.m)),1)
            finally:
                s.close()
            s=WorldStore(path)
            try:
                g=CommandGateway(s,wid)
                self.assertEqual(project_report(g,'research_specimen')[0]['named_staff'],['wu'])
                self.assertEqual(assignments(CommandGateway(s,other).m),[])
                self.assertEqual(project_report(CommandGateway(s,other),'research_specimen')[0]['staff_slots'],0)
                g.m.advance(3)
                self.assertEqual(project_report(g,'research_specimen')[0]['effective_work_units'],4)
            finally:
                s.close()

    def test_capacity_report_reconciles_existing_aggregate_projects(self):
        self.start(8,3)
        capacity=capacity_report(self.g)
        self.assertEqual(capacity['project_slots'],3)
        self.assertEqual(capacity['internal_desk_slots'],0)
        self.assertEqual(capacity['free_slots'],capacity['employee_slots']-3)

    def test_invalid_project_queries_do_not_write(self):
        before=len(self.s.get_events(self.g.m.world_id))
        for bad in ('unknown',42,''):
            with self.assertRaises(ValueError):
                project_report(self.g,bad)
        self.assertEqual(len(self.s.get_events(self.g.m.world_id)),before)

    def test_blocked_project_start_does_not_reserve_named_staff(self):
        self.staff(level=5)
        with self.assertRaises(ValueError):
            self.g.m.start_project('research_ancient_dna',6,1000,1)
        self.assertEqual(assignments(self.g.m),[])
        self.assertFalse(self.ops.roster()[0]['busy'])

    def test_global_capacity_includes_running_desk_and_aggregate_projects(self):
        self.staff(level=1)
        OrganizationScheduler(self.g).set_enabled(True)
        self.g.m.advance(1)
        cap=capacity_report(self.g)
        self.assertEqual(cap['internal_desk_slots'],1)
        self.assertEqual(cap['free_slots'],cap['employee_slots']-1)
        self.start(slots=cap['free_slots'])
        cap=capacity_report(self.g)
        self.assertEqual(cap['project_slots'],cap['employee_slots']-1)
        self.assertEqual(cap['internal_desk_slots'],1)
        self.assertEqual(cap['free_slots'],0)
