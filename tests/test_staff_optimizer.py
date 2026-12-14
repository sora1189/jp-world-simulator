"""07-10 offline regression: deterministic, opt-in desk-work optimization."""
import json
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.department_plans import DepartmentPlans
from jp_core.staff_operations import StaffOperations
from jp_core.staff_handoff import StaffHandoff
from jp_core.staff_wellbeing import StaffWellbeing
from jp_core.staff_optimizer import StaffOptimizer
from jp_core.organization_scheduler import OrganizationScheduler
from jp_core.project_staffing import project_report


class Model:
    def generate(self,question,context,system,validator):
        raw=json.dumps({'choice':context['available_plans'][0]['id'],
                        'reason':'部門目標に沿う内部検討',
                        'steps':['情報の整理','内部文書を点検する']},ensure_ascii=False)
        validator(raw)
        return raw


class StaffOptimizerTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.g=CommandGateway(self.store,create_scenario(self.store,'07-10'))
        self.optimizer=StaffOptimizer(self.g)
        self.staff=StaffOperations(self.g)
        self.wellbeing=StaffWellbeing(self.g)
        self.handoff=StaffHandoff(self.g)

    def setup_research(self,with_second=True,level=5):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','analysis',level)
        if with_second:
            self.g.m.hire('hammond',0,'hire-hammond')
            self.staff.enroll('hammond','dept_research','analysis',4)
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        OrganizationScheduler(self.g).set_enabled(True)

    def prepare_security_fixture(self):
        # The stock 1985 scenario has security marked not_established.
        # Prepare it explicitly in this isolated test world so a legitimate
        # appointment is possible; the optimizer itself cannot establish it.
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            department=entities['dept_security']
            department['state']['status']='preparing'
            self.g.m.save(department)

    def test_default_off_preserves_legacy_selection(self):
        self.setup_research()
        self.assertFalse(self.optimizer.enabled())
        self.g.m.advance(1)
        self.assertEqual(self.staff.tasks()[0]['person_id'],'wu')
        self.assertEqual(self.optimizer.history(),[])

    def test_enable_disable_and_idempotent_event(self):
        self.assertFalse(self.optimizer.enabled())
        self.assertFalse(self.optimizer.set_enabled(False)['enabled'])
        self.assertTrue(self.optimizer.set_enabled(True)['enabled'])
        self.assertTrue(self.optimizer.set_enabled(True)['enabled'])
        self.assertFalse(self.optimizer.set_enabled(False)['enabled'])
        events=[e for e in self.store.get_events(self.g.m.world_id)
                if e['event_type']=='staff_optimizer_setting']
        self.assertEqual([x['payload']['enabled'] for x in events],[True,False])

    def test_readonly_preview_explains_plan_staff_and_safety(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        before_events=len(self.store.get_events(self.g.m.world_id))
        before_tables={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        preview=self.optimizer.preview('dept_research')
        self.assertEqual(preview['next_step']['step_id'],'step-1')
        self.assertEqual(preview['recommended_person_id'],'wu')
        self.assertTrue(preview['ready'])
        self.assertEqual(preview['blocked_reasons'],[])
        self.assertEqual(preview['candidates'][0]['matching_skill'],True)
        self.assertFalse(preview['action_executed'])
        self.assertFalse(preview['external_work_executed'])
        self.assertEqual(preview,self.optimizer.preview('dept_research'))
        self.assertEqual(len(self.store.get_events(self.g.m.world_id)),before_events)
        self.assertEqual({r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")},before_tables)

    def test_fatigue_prefers_rested_suitable_colleague(self):
        self.setup_research()
        self.wellbeing.set_enabled(True)
        self.optimizer.set_enabled(True)
        self.g.m.conn.execute("""INSERT INTO staff_wellbeing_state
            (world_id,person_id,fatigue,updated_date) VALUES(?,?,?,?)""",
            (self.g.m.world_id,'wu',75,'1985-01-01'))
        ranked=self.optimizer.preview('dept_research')['candidates']
        self.assertEqual([x['person_id'] for x in ranked],['hammond','wu'])
        self.assertGreater(ranked[0]['score'],ranked[1]['score'])
        self.g.m.advance(1)
        self.assertEqual(self.staff.tasks()[0]['person_id'],'hammond')
        self.assertEqual(self.optimizer.history()[0]['person_id'],'hammond')

    def test_competence_preferred_when_fatigue_equivalent(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.staff.tasks()[0]['person_id'],'wu')
        entry=self.optimizer.history()[0]
        self.assertEqual(entry['person_id'],'wu')
        self.assertEqual(entry['candidate_count'],2)
        self.assertTrue(entry['skill_matching'])

    def test_wrong_specialty_not_chosen_over_matching_skill(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','technical',5)
        self.g.m.hire('hammond',0,'hire-hammond')
        self.staff.enroll('hammond','dept_research','analysis',1)
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        OrganizationScheduler(self.g).set_enabled(True)
        self.optimizer.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.staff.tasks()[0]['person_id'],'hammond')

    def test_priority_reflects_goal_and_explicit_department_order(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        scores={x['scope']:x for x in self.optimizer.status()['scores']}
        self.assertEqual(scores['dept_research']['goal_priority'],90)
        self.assertEqual(scores['dept_research']['priority'],3)
        self.handoff.set_priority('dept_finance',5)
        self.assertEqual(self.optimizer.status()['scope_order'][0],'dept_finance')
        self.assertGreater(self.optimizer.status()['scores'][2]['score'],0)

    def test_disabled_optimizer_uses_original_scope_order(self):
        before=self.handoff.ordered_scopes()
        self.handoff.set_priority('dept_finance',5)
        self.assertEqual(self.optimizer.ordered_scopes(before),before)
        self.optimizer.set_enabled(True)
        self.assertEqual(self.optimizer.ordered_scopes(before)[0],'dept_finance')

    def test_goal_priority_changes_actual_cross_department_start_order(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','analysis',2)
        self.g.m.hire('hammond',0,'hire-hammond')
        self.prepare_security_fixture()
        self.g.m.appoint('hammond','dept_security')
        self.staff.enroll('hammond','dept_security','operations',2)
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_security')
        OrganizationScheduler(self.g).set_enabled(True)
        self.optimizer.set_enabled(True)
        ranked=self.optimizer.status()['scope_order']
        self.assertLess(ranked.index('dept_security'),ranked.index('dept_research'))
        self.g.m.advance(1)
        starts=[e['payload']['scope'] for e in self.store.get_events(self.g.m.world_id)
                if e['event_type']=='internal_staff_task_started']
        self.assertEqual(starts,['dept_security','dept_research'])

    def test_manual_department_priority_overrides_goal_priority(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','analysis',2)
        self.g.m.hire('hammond',0,'hire-hammond')
        self.prepare_security_fixture()
        self.g.m.appoint('hammond','dept_security')
        self.staff.enroll('hammond','dept_security','operations',2)
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        DepartmentPlans(self.g).propose(Model(),'dept_security')
        OrganizationScheduler(self.g).set_enabled(True)
        self.optimizer.set_enabled(True)
        self.handoff.set_priority('dept_research',5)
        self.g.m.advance(1)
        starts=[e['payload']['scope'] for e in self.store.get_events(self.g.m.world_id)
                if e['event_type']=='internal_staff_task_started']
        self.assertEqual(starts,['dept_research','dept_security'])

    def test_scheduler_off_blocks_readonly_recommendation(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','analysis',2)
        DepartmentPlans(self.g).propose(Model(),'dept_research')
        self.optimizer.set_enabled(True)
        preview=self.optimizer.preview('dept_research')
        self.assertFalse(preview['ready'])
        self.assertIn('organization_scheduler_off',preview['blocked_reasons'])
        self.g.m.advance(2)
        self.assertEqual(self.staff.tasks(),[])

    def test_no_plan_does_not_spawn_desk_work(self):
        self.g.m.hire('wu',0,'hire-wu')
        self.g.m.appoint('wu','dept_research')
        self.staff.enroll('wu','dept_research','analysis',2)
        OrganizationScheduler(self.g).set_enabled(True)
        self.optimizer.set_enabled(True)
        preview=self.optimizer.preview('dept_research')
        self.assertIn('valid_plan_required',preview['blocked_reasons'])
        self.g.m.advance(3)
        self.assertEqual(self.staff.tasks(),[])
        self.assertEqual(self.optimizer.history(),[])

    def test_project_busy_worker_not_recommended_or_reused(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        self.g.m.start_project('research_specimen',9,1000,1)
        preview=self.optimizer.preview('dept_research')
        self.assertEqual(preview['recommended_person_id'],None)
        self.assertIn('valid_plan_required',preview['blocked_reasons'])
        self.assertEqual(project_report(self.g,'research_specimen')[0]['named_staff'],['wu'])
        self.g.m.advance(1)
        self.assertEqual(self.optimizer.history(),[])

    def test_running_task_not_double_assigned(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        self.g.m.advance(1)
        preview=self.optimizer.preview('dept_research')
        self.assertIn('task_already_running',preview['blocked_reasons'])
        self.assertEqual(len(self.staff.tasks()),1)
        before=len(self.optimizer.history())
        self.assertEqual(self.staff.tick()['status'],'unchanged')
        self.assertEqual(len(self.optimizer.history()),before)

    def test_persistence_and_world_separation(self):
        with tempfile.TemporaryDirectory() as directory:
            db=str(Path(directory)/'optimizer.db')
            store=WorldStore(db)
            try:
                wid=create_scenario(store,'one')
                other=create_scenario(store,'two')
                g=CommandGateway(store,wid)
                opt=StaffOptimizer(g)
                opt.set_enabled(True)
                g.m.hire('wu',0,'wu')
                g.m.appoint('wu','dept_research')
                StaffOperations(g).enroll('wu','dept_research','analysis',3)
                DepartmentPlans(g).propose(Model(),'dept_research')
                OrganizationScheduler(g).set_enabled(True)
                g.m.advance(1)
                self.assertEqual(len(opt.history()),1)
            finally:
                store.close()
            store=WorldStore(db)
            try:
                g=CommandGateway(store,wid)
                self.assertTrue(StaffOptimizer(g).enabled())
                self.assertEqual(len(StaffOptimizer(g).history()),1)
                self.assertEqual(StaffOperations(g).tasks()[0]['person_id'],'wu')
                g2=CommandGateway(store,other)
                self.assertFalse(StaffOptimizer(g2).enabled())
                self.assertEqual(StaffOptimizer(g2).history(),[])
            finally:
                store.close()

    def test_invalid_inputs_and_history_limit(self):
        for val in (None,0,'true',1):
            with self.assertRaises(ValueError):
                self.optimizer.set_enabled(val)
        for scope in ('ingen','bogus','',None):
            with self.assertRaises(ValueError):
                self.optimizer.preview(scope)
        for limit in (0,101,True,'10'):
            with self.assertRaises(ValueError):
                self.optimizer.history(limit)

    def test_optimizer_never_approves_or_spends_on_its_own(self):
        self.setup_research()
        self.optimizer.set_enabled(True)
        prior_project=self.g.m.snapshot()[1]['research_specimen']['state']['status']
        before=self.g.context()['inventory']
        self.g.m.advance(2)
        self.assertEqual(self.g.m.snapshot()[1]['research_specimen']['state']['status'],prior_project)
        self.assertEqual(self.g.context()['inventory'],before)
        self.assertEqual(len(self.optimizer.history()),1)
        self.assertTrue(all(e['external_work_executed'] is False
                            for e in self.optimizer.history()))

    def test_completed_work_can_start_next_step_without_ai(self):
        self.setup_research(with_second=False,level=5)
        self.optimizer.set_enabled(True)
        self.g.m.advance(4)
        tasks=self.staff.tasks()
        self.assertEqual(len(tasks),2)
        self.assertEqual(sum(t['status']=='completed' for t in tasks),1)
        self.assertEqual(sum(t['status']=='running' for t in tasks),1)
        self.assertEqual(len(self.optimizer.history()),2)
        self.assertEqual([x['step_id'] for x in self.optimizer.history()],
                         ['step-2','step-1'])
