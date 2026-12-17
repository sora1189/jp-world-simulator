"""07-08 full tests of opt-in working days, leave and fatigue.

All tests use in-memory or temporary-world SQLite; no real save or API.
"""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.staff_wellbeing import StaffWellbeing
from jp_core.staff_operations import StaffOperations
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.department_plans import DepartmentPlans
from jp_core.project_staffing import project_report


class Model:
    def generate(self,question,context,system,validator):
        raw=json.dumps({'choice':context['available_plans'][0]['id'],
                        'reason':'内部分析業務',
                        'steps':['内部分析','社内文書整理']},ensure_ascii=False)
        validator(raw)
        return raw


class StaffWellbeingTest(unittest.TestCase):
    def setUp(self):
        self.s=WorldStore(':memory:')
        self.addCleanup(self.s.close)
        self.g=CommandGateway(self.s,create_scenario(self.s,'wellbeing'))
        self.w=StaffWellbeing(self.g)
        self.ops=StaffOperations(self.g)

    def staff(self,level=1,with_plan=True):
        self.g.m.hire('wu',0,'wu')
        self.g.m.appoint('wu','dept_research')
        if with_plan:
            DepartmentPlans(self.g).propose(Model(),'dept_research')
        self.ops.enroll('wu','dept_research','analysis',level)

    def start(self,days=9,slots=1):
        return self.g.m.start_project('research_specimen',days,1000,slots)

    def test_default_disabled_does_not_affect_day_progress(self):
        self.staff(level=5)
        self.assertFalse(self.w.enabled())
        self.start(days=6)
        self.assertEqual(self.g.m.advance(5)['advanced_days'],5)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['status'],'completed')
        self.assertFalse(self.w.status()['enabled'])

    def test_opt_in_idempotent_and_no_retroactive_attendance(self):
        self.staff()
        self.assertFalse(self.w.set_enabled(False)['enabled'])
        self.assertTrue(self.w.set_enabled(True)['enabled'])
        self.assertTrue(self.w.set_enabled(True)['enabled'])
        self.assertEqual(len(self.w.attendance_history('wu')),0)
        self.assertEqual(sum(x['event_type']=='staff_wellbeing_setting'
                             for x in self.s.get_events(self.g.m.world_id)),1)

    def test_workday_fatigue_and_weekend_recovery(self):
        self.staff()
        OrganizationScheduler(self.g).set_enabled(True)
        self.w.set_enabled(True)
        self.g.m.advance(3)  # Jan 2-4 (Wed-Fri).
        self.assertEqual(self.w.status('wu')['employees'][0]['fatigue'],30)
        self.g.m.advance(2)  # Jan 5-6 weekend recovery.
        self.assertEqual(self.w.status('wu')['employees'][0]['fatigue'],0)
        history=self.w.attendance_history('wu')
        self.assertEqual(history[0]['status'],'weekend')
        self.assertEqual(history[1]['status'],'weekend')
        self.assertEqual(history[2]['status'],'working')

    def test_weekend_pauses_internal_desk_task(self):
        self.staff()
        OrganizationScheduler(self.g).set_enabled(True)
        self.w.set_enabled(True)
        self.g.m.advance(3)
        before=self.ops.tasks()[0]['progress_units']
        self.g.m.advance(2)
        self.assertEqual(self.ops.tasks()[0]['progress_units'],before)
        self.assertEqual(self.ops.tasks()[0]['status'],'running')
        self.g.m.advance(1)
        self.assertGreater(self.ops.tasks()[0]['progress_units'],before)

    def test_future_leave_pauses_desk_without_cancelling(self):
        self.staff()
        OrganizationScheduler(self.g).set_enabled(True)
        self.w.set_enabled(True)
        self.w.request_leave('wu','1985-01-03','1985-01-04')
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['status'],'running')
        self.g.m.advance(2)
        self.assertEqual(self.ops.tasks()[0]['progress_units'],0)
        self.assertEqual([x['status'] for x in self.w.attendance_history('wu')[:2]],
                         ['leave','leave'])

    def test_auto_fatigue_threshold_forces_recovery(self):
        self.staff()
        OrganizationScheduler(self.g).set_enabled(True)
        self.w.set_enabled(True)
        self.g.m.conn.execute("""INSERT INTO staff_wellbeing_state VALUES(?,?,?,?)""",
                              (self.g.m.world_id,'wu',85,'1985-01-01'))
        self.g.m.advance(1)
        self.assertEqual(self.w.attendance_history('wu')[0]['status'],'fatigue_recovery')
        self.assertEqual(self.w.status('wu')['employees'][0]['fatigue'],60)
        self.assertEqual(self.ops.tasks(),[])
        self.g.m.advance(1)
        self.assertEqual(self.ops.tasks()[0]['status'],'running')

    def test_named_project_pauses_on_weekends(self):
        self.staff()
        self.w.set_enabled(True)
        self.start(days=8)
        self.g.m.advance(5)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['calendar_days'],5)
        self.assertEqual(report['effective_work_units'],3)
        self.assertEqual(report['status'],'running')

    def test_anonymous_project_staff_preserve_weekend_work(self):
        self.staff()
        self.w.set_enabled(True)
        self.start(days=8,slots=2)
        self.g.m.advance(5)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['calendar_days'],5)
        self.assertEqual(report['effective_work_units'],5)

    def test_weekend_suppresses_skill_bonus(self):
        self.staff(level=5)
        self.w.set_enabled(True)
        self.start(days=6)
        result=self.g.m.advance(7)
        self.assertEqual(result['advanced_days'],7)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['calendar_days'],7)
        self.assertEqual(report['effective_work_units'],6)
        self.assertEqual(report['status'],'completed')

    def test_skill_bonus_resumes_on_third_actual_workday_after_leave(self):
        self.staff(level=5)
        self.w.set_enabled(True)
        self.w.request_leave('wu','1985-01-04','1985-01-04')
        self.start(days=9)
        self.g.m.advance(6)  # Jan 2-7; leave Friday, weekend Sat/Sun.
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['calendar_days'],6)
        self.assertEqual(report['effective_work_units'],4)
        events=[e for e in self.s.get_events(self.g.m.world_id)
                if e['event_type']=='project_staff_skill_bonus']
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['game_date'],'1985-01-07')

    def test_leave_suppresses_skill_bonus_day_three(self):
        self.staff(level=5)
        self.w.set_enabled(True)
        self.w.request_leave('wu','1985-01-04','1985-01-04')
        self.start(days=8)
        self.g.m.advance(3)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['effective_work_units'],2)
        self.assertEqual(report['status'],'running')

    def test_leave_validation_duplicate_and_cancel(self):
        self.staff()
        self.w.set_enabled(True)
        for days in [('1985-01-01','1985-01-02'),
                     ('1985-02-01','1985-01-31'),
                     ('1985-02-01','1985-04-01'),
                     ('invalid','1985-02-01')]:
            with self.assertRaises(ValueError):
                self.w.request_leave('wu',*days)
        self.assertEqual(self.w.request_leave('wu','1985-01-10','1985-01-12')['status'],'scheduled')
        with self.assertRaises(ValueError):
            self.w.request_leave('wu','1985-01-11','1985-01-14')
        self.assertEqual(self.w.cancel_leave('wu','1985-01-10')['status'],'cancelled')
        self.assertEqual(self.w.status('wu')['employees'][0]['leave'],[])
        with self.assertRaises(ValueError):
            self.w.cancel_leave('wu','1985-01-10')

    def test_leave_rejects_unregistered_employee(self):
        self.staff()
        with self.assertRaises(ValueError):
            self.w.request_leave('hammond','1985-01-09','1985-01-09')
        with self.assertRaises(ValueError):
            self.w.status('hammond')

    def test_attendance_tick_idempotence(self):
        self.staff()
        self.w.set_enabled(True)
        self.start(days=9)
        self.g.m.advance(1)
        first=self.w.attendance_history('wu')
        count=len(self.s.get_events(self.g.m.world_id))
        same=self.w.daily_tick(self.g.context()['date'])
        self.assertEqual(same['employees'],[])
        self.assertEqual(self.w.attendance_history('wu'),first)
        self.assertEqual(len(self.s.get_events(self.g.m.world_id)),count)

    def test_resume_after_disabling_without_breaking_legacy_rules(self):
        self.staff()
        self.w.set_enabled(True)
        self.start(days=9)
        self.g.m.advance(3)
        self.w.set_enabled(False)
        self.g.m.advance(2)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['effective_work_units'],5)
        self.assertFalse(self.w.enabled())

    def test_salaries_and_inventory_unchanged_by_wellbeing(self):
        worlds=[CommandGateway(self.s,create_scenario(self.s,'control')),
                CommandGateway(self.s,create_scenario(self.s,'optin'))]
        for g in worlds:
            g.m.hire('wu',0,'wu')
            g.m.appoint('wu','dept_research')
            StaffOperations(g).enroll('wu','dept_research','analysis',1)
        StaffWellbeing(worlds[1]).set_enabled(True)
        for g in worlds:
            g.m.advance(3)
        self.assertEqual(worlds[0].context()['cash_cents'],worlds[1].context()['cash_cents'])
        self.assertEqual(worlds[0].context()['inventory'],worlds[1].context()['inventory'])

    def test_reopen_and_multi_world_isolation(self):
        with tempfile.TemporaryDirectory() as folder:
            path=str(Path(folder)/'world.db')
            store=WorldStore(path)
            try:
                wid=create_scenario(store,'main')
                other=create_scenario(store,'other')
                g=CommandGateway(store,wid)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                StaffOperations(g).enroll('wu','dept_research','analysis',1)
                wb=StaffWellbeing(g)
                wb.set_enabled(True)
                wb.request_leave('wu','1985-01-10','1985-01-12')
                g.m.start_project('research_specimen',9,1000,1)
                g.m.advance(2)
                before=wb.attendance_history('wu')
                self.assertFalse(StaffWellbeing(CommandGateway(store,other)).enabled())
            finally:
                store.close()
            store=WorldStore(path)
            try:
                g=CommandGateway(store,wid)
                wb=StaffWellbeing(g)
                self.assertTrue(wb.enabled())
                self.assertEqual(wb.attendance_history('wu'),before)
                self.assertEqual(wb.status('wu')['employees'][0]['leave'][0]['from_day'],'1985-01-10')
                self.assertFalse(StaffWellbeing(CommandGateway(store,other)).enabled())
                self.assertEqual(StaffWellbeing(CommandGateway(store,other)).status()['employees'],[])
            finally:
                store.close()

    def test_invalid_controls_and_history_bounds(self):
        self.staff()
        for x in ('true',1,None):
            with self.assertRaises(ValueError):
                self.w.set_enabled(x)
        for x in ('30',0,101,True):
            with self.assertRaises(ValueError):
                self.w.attendance_history('wu',x)
        with self.assertRaises(ValueError):
            self.w.attendance_history('')
        with self.assertRaises(ValueError):
            self.w.status('none')

    def test_leave_on_first_project_day_preserves_anonymous_slot(self):
        self.staff(level=5)
        self.w.set_enabled(True)
        self.w.request_leave('wu','1985-01-02','1985-01-02')
        self.start(days=8,slots=1)
        report=project_report(self.g,'research_specimen')[0]
        self.assertEqual(report['named_staff'],[])
        self.assertEqual(report['anonymous_slots'],1)
        self.g.m.advance(1)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['effective_work_units'],1)

    def test_high_fatigue_on_first_project_day_does_not_reserve(self):
        self.staff(level=5)
        self.w.set_enabled(True)
        self.g.m.conn.execute("""INSERT INTO staff_wellbeing_state VALUES(?,?,?,?)""",
                              (self.g.m.world_id,'wu',90,'1985-01-01'))
        self.start(days=8,slots=1)
        self.assertEqual(project_report(self.g,'research_specimen')[0]['named_staff'],[])
        self.assertEqual(project_report(self.g,'research_specimen')[0]['anonymous_slots'],1)
