"""07-09 deterministic internal desk substitution and return-to-owner tests."""
import json
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.staff_operations import StaffOperations
from jp_core.staff_wellbeing import StaffWellbeing
from jp_core.staff_handoff import StaffHandoff
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.project_staffing import assignments, project_report


class Model:
    def generate(self,question,context,system,validator):
        raw=json.dumps({'choice':context['available_plans'][0]['id'],
                        'reason':'社内分析の検討',
                        'steps':['社内資料をまとめる','調査結果を確認する']},ensure_ascii=False)
        validator(raw)
        return raw


class StaffHandoffTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'07-09'))
        self.ops=StaffOperations(self.g)
        self.wb=StaffWellbeing(self.g)
        self.h=StaffHandoff(self.g)

    def setup_staff(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        self.ops.enroll('wu','dept_research','analysis',1)
        self.g.m.hire('hammond',0,'hire-hammond')
        self.ops.enroll('hammond','dept_research','analysis',1)
        OrganizationScheduler(self.g).set_enabled(True)
        self.wb.set_enabled(True)
        return self.ops

    def start_wu(self):
        self.setup_staff()
        self.h.set_enabled(True)
        self.g.m.advance(1)  # Jan 2: deterministic tie -> hammond ahead of wu.
        # The tie-order sorts by ID; start with only Wu for tests that need him.
        return self.ops.tasks()[0]

    def setup_owner_wu(self,enable=True):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        self.ops.enroll('wu','dept_research','analysis',1)
        OrganizationScheduler(self.g).set_enabled(True)
        self.wb.set_enabled(True)
        if enable:
            self.h.set_enabled(True)
        self.g.m.advance(1) # Jan 2: Wu assigned, progress zero.
        task=self.ops.tasks()[0]
        self.assertEqual(task['person_id'],'wu')
        self.g.m.hire('hammond',0,'hire-hammond')
        self.ops.enroll('hammond','dept_research','analysis',1)
        return task

    def test_default_off_priority_and_idempotent_settings(self):
        self.setup_staff()
        self.assertFalse(self.h.enabled())
        self.assertFalse(self.h.set_enabled(False)['enabled'])
        self.assertEqual(self.h.priority('dept_research'),3)
        self.assertEqual(self.h.set_priority('dept_research',5)['priority'],5)
        self.assertEqual(self.h.set_priority('dept_research',5)['priority'],5)
        self.assertTrue(self.h.set_enabled(True)['enabled'])
        self.assertTrue(self.h.set_enabled(True)['enabled'])
        self.assertEqual(self.h.status()['priorities']['dept_research'],5)
        events=self.s.get_events(self.g.m.world_id)
        self.assertEqual(sum(x['event_type']=='staff_handoff_setting' for x in events),1)
        self.assertEqual(sum(x['event_type']=='staff_handoff_priority_changed' for x in events),1)

    def test_priority_validation_and_scope_order(self):
        self.h.set_enabled(True)
        for val in (0,6,True,'5',None):
            with self.assertRaises(ValueError):
                self.h.set_priority('dept_research',val)
        for scope in ('ingen','missing',None):
            with self.assertRaises(ValueError):
                self.h.set_priority(scope,5)
        for val in ('on',1,None):
            with self.assertRaises(ValueError):
                self.h.set_enabled(val)
        self.h.set_priority('dept_research',5)
        self.h.set_priority('dept_finance',1)
        self.assertEqual(self.h.ordered_scopes()[0],'dept_research')
        self.assertEqual(self.h.ordered_scopes()[-1],'dept_finance')

    def test_leave_causes_same_department_handoff_no_lost_progress(self):
        task=self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)  # substitute on Jan 3
        now=self.ops.tasks()[0]
        self.assertEqual(now['person_id'],'hammond')
        self.assertEqual(now['owner_id'],'wu')
        self.assertTrue(now['temporarily_assigned'])
        self.assertEqual(now['progress_units'],1)
        transitions=self.h.history()
        self.assertEqual(len(transitions),1)
        self.assertEqual(transitions[0]['event_type'],'internal_staff_task_handed_off')
        self.assertEqual(transitions[0]['retained_progress_units'],0)
        self.assertFalse(transitions[0]['external_work_executed'])

    def test_substitute_fatigue_charged_only_to_actual_worker(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        fatigue={m['person_id']:m['fatigue']
                 for m in self.wb.status()['employees']}
        self.assertEqual(fatigue['wu'],0)
        self.assertEqual(fatigue['hammond'],15)
        self.g.m.advance(1)
        fatigue={m['person_id']:m['fatigue']
                 for m in self.wb.status()['employees']}
        self.assertEqual(fatigue['wu'],15)
        self.assertEqual(fatigue['hammond'],0)
        reconciled=[e for e in self.s.get_events(self.g.m.world_id)
                    if e['event_type']=='staff_attendance_reconciled']
        self.assertGreaterEqual(len(reconciled),2)

    def test_original_owner_cannot_be_removed_while_substitute_works(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        with self.assertRaises(ValueError):
            self.ops.release('wu')
        with self.assertRaises(ValueError):
            self.ops.release('hammond')
        self.assertEqual(len(self.ops.roster()),2)

    def test_original_worker_return_restores_and_retains_progress(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(2) # Thu delegate, Fri restore
        task=self.ops.tasks()[0]
        self.assertEqual(task['person_id'],'wu')
        self.assertEqual(task['owner_id'],'wu')
        self.assertFalse(task['temporarily_assigned'])
        self.assertEqual(task['progress_units'],2)
        self.assertEqual([x['event_type'] for x in self.h.history()],
                         ['internal_staff_task_restored','internal_staff_task_handed_off'])
        self.assertEqual(self.h.history()[0]['retained_progress_units'],1)

    def test_disabled_switch_does_not_delegate(self):
        self.setup_owner_wu(enable=False)
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        task=self.ops.tasks()[0]
        self.assertEqual(task['person_id'],'wu')
        self.assertEqual(task['progress_units'],0)
        self.assertEqual(self.h.history(),[])

    def test_no_delegate_if_colleague_is_on_leave(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.wb.request_leave('hammond','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['person_id'],'wu')
        self.assertEqual(self.ops.tasks()[0]['progress_units'],0)

    def test_no_delegate_if_colleague_occupied_by_research_project(self):
        self.setup_owner_wu()
        self.g.m.start_project('research_specimen',9,1000,1)
        self.assertEqual([a['person_id'] for a in assignments(self.g.m)],['hammond'])
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['person_id'],'wu')
        self.assertEqual(self.ops.tasks()[0]['progress_units'],0)

    def test_original_owner_is_not_recruited_into_project_during_handoff(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['person_id'],'hammond')
        self.assertEqual(self.ops.tasks()[0]['progress_units'],1)
        # A temporarily absent original owner still has reserved ownership
        # and cannot be drafted into a newly started research project.
        self.g.m.start_project('research_specimen',9,1000,1)
        self.assertEqual(assignments(self.g.m),[])
        self.g.m.advance(1)
        # Starting research changes the department plan's options/signature.
        # 07-06 deliberately cancels invalidated desk plans rather than
        # restoring or continuing their now-stale work.
        task=self.ops.tasks()[0]
        self.assertEqual(task['status'],'cancelled')
        self.assertEqual(task['person_id'],'hammond')
        self.assertEqual(task['owner_id'],'wu')
        self.assertEqual(task['progress_units'],1)
        self.assertEqual(len(self.h.history()),1)
        self.assertEqual(self.h.history()[0]['event_type'],
                         'internal_staff_task_handed_off')
        self.assertEqual(
            project_report(self.g,'research_specimen')[0]['status'],'running')

    def test_handoff_off_during_substitute_does_not_force_return(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.h.set_enabled(False)
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['person_id'],'hammond')
        self.assertEqual(self.ops.tasks()[0]['progress_units'],2)
        self.assertEqual(len(self.h.history()),1)

    def test_resume_switch_restores_owner_on_next_eligible_day(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.h.set_enabled(False)
        self.g.m.advance(1) # Fri, still with Hammond
        self.h.set_enabled(True)
        self.g.m.advance(3) # Sat, Sun, Mon
        self.assertEqual(self.ops.tasks()[0]['person_id'],'wu')
        self.assertEqual(len(self.h.history()),2)

    def test_single_worker_cannot_receive_multiple_assignments(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        self.assertEqual(sum(t['status']=='running' for t in self.ops.tasks()),1)
        self.assertEqual(sum(m['busy'] for m in self.ops.roster()),1)
        self.assertFalse(self.ops.roster()[0]['project_assigned'])

    def test_no_funds_inventory_or_project_action_from_handoff(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        before=self.g.m.snapshot()[1]['research_specimen']['state']['status']
        self.g.m.advance(1)
        self.assertEqual(self.g.m.snapshot()[1]['research_specimen']['state']['status'],before)
        for change in self.h.history():
            self.assertFalse(change['external_work_executed'])

    def test_handoff_history_query_validation_and_isolation(self):
        self.setup_owner_wu()
        for n in (0,101,True,'20'):
            with self.assertRaises(ValueError):
                self.h.history(n)
        other=CommandGateway(self.s,create_scenario(self.s,'other'))
        self.assertFalse(StaffHandoff(other).enabled())
        self.assertFalse(StaffHandoff(other).history())
        self.assertFalse(StaffHandoff(other).status()['temporary_assignments'])

    def test_saved_handoff_survives_sqlite_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=str(Path(tmp)/'staff.db')
            s=WorldStore(path)
            try:
                wid=create_scenario(s,'durable')
                g=CommandGateway(s,wid)
                g.m.hire('wu',0,'w')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(Model(),'dept_research')
                StaffOperations(g).enroll('wu','dept_research','analysis',1)
                OrganizationScheduler(g).set_enabled(True)
                StaffWellbeing(g).set_enabled(True)
                StaffHandoff(g).set_enabled(True)
                g.m.advance(1)
                g.m.hire('hammond',0,'h')
                StaffOperations(g).enroll('hammond','dept_research','analysis',1)
                StaffWellbeing(g).request_leave('wu','1985-01-03','1985-01-03')
                g.m.advance(1)
                before=StaffOperations(g).tasks()[0]['progress_units']
            finally:
                s.close()
            s=WorldStore(path)
            try:
                g=CommandGateway(s,wid)
                self.assertTrue(StaffHandoff(g).enabled())
                self.assertEqual(StaffOperations(g).tasks()[0]['owner_id'],'wu')
                self.assertEqual(StaffOperations(g).tasks()[0]['progress_units'],before)
                g.m.advance(1)
                self.assertEqual(StaffOperations(g).tasks()[0]['person_id'],'wu')
                self.assertEqual(len(StaffHandoff(g).history()),2)
            finally:
                s.close()

    def test_handoff_same_day_tick_idempotent(self):
        self.setup_owner_wu()
        self.wb.request_leave('wu','1985-01-03','1985-01-03')
        self.g.m.advance(1)
        before=self.h.history()
        self.assertEqual(self.ops.tick()['status'],'unchanged')
        self.assertEqual(self.h.history(),before)

    def test_nonexistent_settings_are_read_only(self):
        self.assertFalse(self.h.enabled())
        self.assertEqual(self.h.history(),[])
        self.assertEqual(self.h.status()['temporary_assignments'],[])
        tables={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertNotIn('staff_task_owners',tables)
