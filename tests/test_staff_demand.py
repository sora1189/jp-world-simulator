"""Phase 07-11 complete offline coverage of staffing demand and advice."""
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
from jp_core.staff_demand import StaffDemand
from jp_core.project_staffing import project_report
from jp_core.organization_scheduler import OrganizationScheduler


class Model:
    def generate(self,question,context,system,validator):
        raw=json.dumps({'choice':context['available_plans'][0]['id'],
                        'reason':'既存資料を整理する',
                        'steps':['検討項目の記録','文書を確認する']},ensure_ascii=False)
        validator(raw)
        return raw


class StaffDemandTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g=CommandGateway(self.store,create_scenario(self.store,'07-11'))
        self.d=StaffDemand(self.g)
        self.ops=StaffOperations(self.g)
        self.w=StaffWellbeing(self.g)

    def setup_research(self,with_staff=True,with_plan=True):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        if with_staff:
            self.ops.enroll('wu','dept_research','analysis',3)
        if with_plan:
            DepartmentPlans(self.g).propose(Model(),'dept_research')
        OrganizationScheduler(self.g).set_enabled(True)

    def research(self,report):
        return next(x for x in report['departments'] if x['scope']=='dept_research')

    def test_initial_read_only_and_no_demand(self):
        before=self.g.m.snapshot()
        events=len(self.store.get_events(self.g.m.world_id))
        tables={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        result=self.d.analyze()
        self.assertEqual(result['horizon_days'],7)
        self.assertEqual(result['company']['active_project_slots'],0)
        self.assertEqual(result['company']['additional_pending_desk_slots'],0)
        self.assertEqual(result['company']['estimated_additional_people'],0)
        self.assertEqual(result['proposals'],[])
        self.assertEqual(self.g.m.snapshot(),before)
        self.assertEqual(len(self.store.get_events(self.g.m.world_id)),events)
        self.assertEqual({r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")},tables)
        self.assertFalse(result['action_executed'])
        self.assertEqual(result['api_calls'],0)

    def test_valid_selected_plan_creates_one_hypothetical_demand_seat(self):
        self.setup_research()
        report=self.d.analyze(7)
        row=self.research(report)
        self.assertTrue(row['plan_valid'])
        self.assertEqual(row['pending_steps'],2)
        self.assertEqual(row['demand_slots'],1)
        self.assertEqual(report['company']['additional_pending_desk_slots'],1)
        self.assertEqual(row['free_named_staff'],1)
        self.assertEqual(row['uncovered_days'],0)

    def test_no_registered_staff_creates_department_recruitment_suggestion(self):
        self.setup_research(with_staff=False)
        report=self.d.analyze()
        row=self.research(report)
        self.assertIn('no_registered_department_staff',row['shortage_reasons'])
        suggestions=[x for x in report['proposals'] if x['scope']=='dept_research']
        self.assertEqual(len(suggestions),1)
        self.assertEqual(suggestions[0]['recommended_skill'],'analysis')
        self.assertEqual(suggestions[0]['kind'],'enroll_or_reassign_candidate')
        self.assertTrue(suggestions[0]['requires_executive_approval'])

    def test_no_plan_no_hiring_suggestion(self):
        self.setup_research(with_plan=False)
        report=self.d.analyze()
        self.assertFalse(self.research(report)['plan_valid'])
        self.assertEqual(self.research(report)['demand_slots'],0)
        self.assertEqual(report['proposals'],[])

    def test_weekends_are_excluded_only_with_wellbeing_enabled(self):
        self.setup_research()
        self.assertEqual(self.research(self.d.analyze(7))['uncovered_days'],0)
        self.w.set_enabled(True)
        result=self.research(self.d.analyze(7))
        self.assertEqual(result['uncovered_days'],2)
        self.assertEqual([x['day'] for x in result['calendar'] if x['shortage']],
                         ['1985-01-05','1985-01-06'])
        self.assertIn('scheduled_unavailability',result['shortage_reasons'])

    def test_approved_future_leave_is_counted(self):
        self.setup_research()
        self.w.set_enabled(True)
        self.w.request_leave('wu','1985-01-03','1985-01-04')
        # Four days from 1985-01-01 are Jan 2-5. The last day is
        # Saturday, so the 2 leave days + 1 weekend day total 3.
        report=self.research(self.d.analyze(4))
        self.assertEqual(report['uncovered_days'],3)
        self.assertEqual([d['day'] for d in report['calendar'] if d['shortage']],
                         ['1985-01-03','1985-01-04','1985-01-05'])
        self.assertEqual(report['calendar'][1]['staff_ids'],[])
        self.assertEqual(report['calendar'][0]['staff_ids'],['wu'])

    def test_current_future_fatigue_is_not_simulated(self):
        self.setup_research()
        self.w.set_enabled(True)
        self.g.m.conn.execute("""INSERT INTO staff_wellbeing_state VALUES(?,?,?,?)""",
                              (self.g.m.world_id,'wu',75,'1985-01-01'))
        report=self.d.analyze(3)
        self.assertIn('weekends_and_approved_future_leave_only;future_fatigue_not_simulated',
                      report['assumptions'])
        self.assertEqual(self.research(report)['uncovered_days'],0)

    def test_running_internal_task_is_not_double_counted(self):
        self.setup_research()
        self.g.m.advance(1)
        result=self.d.analyze()
        row=self.research(result)
        self.assertEqual(row['running_tasks'],1)
        self.assertEqual(row['pending_steps'],1)
        self.assertEqual(row['demand_slots'],1)
        self.assertEqual(result['company']['active_desk_slots'],1)
        self.assertEqual(result['company']['additional_pending_desk_slots'],0)
        self.assertEqual(row['free_named_staff'],0)

    def test_active_research_project_seat_is_counted(self):
        self.setup_research()
        self.g.m.start_project('research_specimen',9,1000,1)
        result=self.d.analyze()
        self.assertEqual(result['company']['active_project_slots'],1)
        self.assertEqual(result['company']['additional_pending_desk_slots'],0)
        self.assertFalse(self.research(result)['plan_valid'])
        self.assertEqual(project_report(self.g,'research_specimen')[0]['staff_slots'],1)

    def test_department_filter_does_not_hide_company_demand(self):
        self.setup_research()
        all_report=self.d.analyze(10)
        scoped=self.d.analyze(10,'dept_research')
        self.assertEqual(len(scoped['departments']),1)
        self.assertEqual(scoped['company'],all_report['company'])
        self.assertTrue(all(p['scope'] in ('dept_research','ingen')
                            for p in scoped['proposals']))

    def test_named_employees_on_projects_not_in_free_staff(self):
        self.setup_research()
        self.g.m.start_project('research_specimen',9,1000,1)
        result=self.research(self.d.analyze())
        self.assertEqual(result['free_named_staff'],0)
        self.assertEqual(result['committed_staff'],1)

    def test_proposal_record_never_hires_or_appoints(self):
        self.setup_research(with_staff=False)
        before=self.g.m.snapshot()
        events_before=len(self.store.get_events(self.g.m.world_id))
        result=self.d.record_proposal(7)
        self.assertEqual(result['status'],'recorded')
        self.assertEqual(len(self.d.proposal_history()),1)
        self.assertEqual(self.g.m.snapshot(),before)
        self.assertEqual(len(self.store.get_events(self.g.m.world_id)),events_before+1)
        self.assertFalse(result['action_executed'])
        self.assertEqual(result['api_calls'],0)

    def test_repeated_same_day_record_is_idempotent(self):
        self.setup_research(with_staff=False)
        self.assertEqual(self.d.record_proposal()['status'],'recorded')
        self.assertEqual(self.d.record_proposal()['status'],'unchanged')
        self.assertEqual(len(self.d.proposal_history()),1)

    def test_no_proposal_means_no_event(self):
        self.setup_research(with_plan=False)
        before=len(self.store.get_events(self.g.m.world_id))
        result=self.d.record_proposal()
        self.assertEqual(result['status'],'no_recommendations')
        self.assertEqual(len(self.store.get_events(self.g.m.world_id)),before)

    def test_invalid_horizons_scopes_and_history_limits(self):
        for n in (0,31,True,'7',None):
            with self.assertRaises(ValueError):
                self.d.analyze(n)
        for scope in ('ingen','invalid','',None):
            if scope is None:
                continue
            with self.assertRaises(ValueError):
                self.d.analyze(7,scope)
        for n in (0,101,True,'30'):
            with self.assertRaises(ValueError):
                self.d.proposal_history(n)

    def test_company_shortfall_is_explicit_and_recruitment_only_advisory(self):
        # Research plans depend on research project availability and
        # headcount, so an abrupt capacity reduction would invalidate
        # that plan. Use two manual-evidence departments whose approved
        # outline plans remain valid under the reduced staffing scenario.
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_finance')
        self.ops.enroll('wu','dept_finance','analysis',2)
        DepartmentPlans(self.g).propose(Model(),'dept_finance')
        self.g.m.hire('hammond',0,'hire-hammond')
        self.g.m.appoint('hammond','dept_admin')
        self.ops.enroll('hammond','dept_admin','administration',2)
        DepartmentPlans(self.g).propose(Model(),'dept_admin')
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            company=entities['ingen']
            company['state']['staff_count']=2  # 1 player + 1 available seat
            self.g.m.save(company)
        before=self.g.m.snapshot()
        report=self.d.analyze(3)
        self.assertTrue(next(r for r in report['departments']
                             if r['scope']=='dept_finance')['plan_valid'])
        self.assertTrue(next(r for r in report['departments']
                             if r['scope']=='dept_admin')['plan_valid'])
        self.assertEqual(report['company']['additional_pending_desk_slots'],2)
        self.assertEqual(report['company']['estimated_simultaneous_required_slots'],2)
        self.assertEqual(report['company']['estimated_additional_people'],1)
        hire=report['proposals'][0]
        self.assertEqual(hire['kind'],'review_recruitment')
        self.assertEqual(hire['minimum_people'],1)
        self.assertTrue(hire['requires_executive_approval'])
        self.assertEqual(self.g.m.snapshot(),before)

    def test_report_is_stable_and_future_estimate_never_creates_events(self):
        self.setup_research()
        self.w.set_enabled(True)
        before=len(self.store.get_events(self.g.m.world_id))
        first=self.d.analyze(30)
        self.assertEqual(first,self.d.analyze(30))
        self.assertEqual(len(self.research(first)['calendar']),30)
        self.assertEqual(len(self.store.get_events(self.g.m.world_id)),before)
        self.assertEqual(self.d.proposal_history(),[])

    def test_multiworld_isolation(self):
        self.setup_research(with_staff=False)
        self.d.record_proposal()
        other=CommandGateway(self.store,create_scenario(self.store,'other'))
        self.assertEqual(StaffDemand(other).proposal_history(),[])
        self.assertEqual(StaffDemand(other).analyze()['proposals'],[])

    def test_history_survives_sqlite_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=WorldStore(str(Path(tmp)/'history.sqlite'))
            try:
                world=create_scenario(store,'history')
                g=CommandGateway(store,world)
                g.m.hire('wu',0,'hire-wu')
                g.m.appoint('wu','dept_research')
                DepartmentPlans(g).propose(Model(),'dept_research')
                d=StaffDemand(g)
                self.assertEqual(d.record_proposal()['status'],'recorded')
            finally:
                store.close()
            store=WorldStore(str(Path(tmp)/'history.sqlite'))
            try:
                d=StaffDemand(CommandGateway(store,world))
                self.assertEqual(len(d.proposal_history()),1)
                self.assertEqual(d.proposal_history()[0]['proposals'][0]['scope'],
                                 'dept_research')
            finally:
                store.close()

    def test_stale_plan_not_treated_as_fresh_work(self):
        self.setup_research()
        self.g.m.start_project('research_specimen',9,1000,1)
        result=self.research(self.d.analyze())
        self.assertEqual(result['pending_steps'],0)
        self.assertFalse(result['plan_valid'])

    def test_proposals_do_not_spend_or_create_project(self):
        self.setup_research(with_staff=False)
        before=self.g.m.snapshot()
        self.d.analyze(7)
        self.d.record_proposal(7)
        self.assertEqual(self.g.m.snapshot(),before)
        self.assertEqual(before[1]['research_specimen']['state']['status'],
                         'not_started')
