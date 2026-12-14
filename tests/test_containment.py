"""08-03 containment: declared inspection, planning links, safety guardrails."""
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.containment import Containment
from jp_core.power_grid import PowerGrid


class ContainmentTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'containment')
        self.g=CommandGateway(self.store,self.wid)
        self.c=Containment(self.g)

    def state(self,id,**values):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            entity=entities[id]
            entity['state'].update(values)
            self.g.m.save(entity)

    def inspect(self,check='barrier',result='pass',evidence='Visual check'):
        return self.c.record('raptor_pen',check,result,'muldoon',evidence)

    def prepare(self):
        self.g.m.hire('muldoon',0,'hired-muldoon')
        self.state('raptor_pen',status='active')

    def complete(self):
        self.prepare()
        self.state('power',status='active')
        self.state('dept_security',status='active',head_id='muldoon')
        grid=PowerGrid(self.g)
        grid.generator('power',500)
        grid.connect('raptor_pen','power',50)
        for check in ('barrier','gate','backup','emergency_access'):
            self.inspect(check)

    def enclosure(self):
        return self.c.site('nublar')['enclosures'][0]

    def events(self):
        return [x for x in self.store.get_events(self.wid)
                if x['event_type']=='containment_inspection_declared']

    def test_initial_unknown(self):
        report=self.enclosure()
        self.assertFalse(report['facility_active'])
        self.assertFalse(report['planning_review_ready'])
        self.assertEqual(len(report['missing_or_expired_checks']),4)
        self.assertFalse(report['safety_approved'])

    def test_read_only_does_not_create_table(self):
        before=self.g.m.conn.total_changes
        self.c.overview()
        self.assertEqual(before,self.g.m.conn.total_changes)
        self.assertFalse(self.c._exists())

    def test_both_islands_independent(self):
        sites=self.c.overview()['sites']
        self.assertEqual([x['site_id'] for x in sites],['nublar','sorna'])
        self.assertEqual(sites[1]['enclosures'],[])

    def test_reject_non_enclosure(self):
        self.prepare()
        with self.assertRaises(ValueError):
            self.c.record('visitor_center','barrier','pass','muldoon','note')

    def test_reject_invalid_site(self):
        for site in ('research_base','',None,True,0):
            with self.assertRaises(ValueError):
                self.c.site(site)

    def test_requires_active_inspector(self):
        with self.assertRaises(ValueError):
            self.inspect()
        self.assertFalse(self.c._exists())

    def test_hired_employee_can_declare(self):
        self.prepare()
        self.assertEqual(self.inspect()['status'],'recorded')
        check=self.enclosure()['checks'][0]
        self.assertEqual(check['check_id'],'barrier')
        self.assertTrue(check['declared_ok'])

    def test_evidence_required(self):
        self.prepare()
        for value in ('', '  ',None,42,'x'*501):
            with self.assertRaises(ValueError):
                self.c.record('raptor_pen','barrier','pass','muldoon',value)

    def test_only_known_checks(self):
        self.prepare()
        with self.assertRaises(ValueError):
            self.inspect('electric_fence_test')

    def test_result_must_be_pass_or_fail(self):
        self.prepare()
        for value in ('unknown',True,None,1):
            with self.assertRaises(ValueError):
                self.inspect(result=value)

    def test_bad_inspector_rejected(self):
        self.prepare()
        for person in ('player','wu','nobody','',True,None):
            with self.assertRaises(ValueError):
                self.c.record('raptor_pen','barrier','pass',person,'checked')

    def test_failed_check_remains_missing(self):
        self.prepare()
        self.inspect(result='fail')
        self.assertIn('barrier',self.enclosure()['missing_or_expired_checks'])
        self.assertFalse(self.enclosure()['checks'][0]['declared_ok'])

    def test_idempotent_same_day_record(self):
        self.prepare()
        self.inspect()
        self.assertEqual(self.inspect()['status'],'unchanged')
        self.assertEqual(len(self.events()),1)

    def test_result_change_audited(self):
        self.prepare()
        self.inspect(result='fail')
        self.inspect(result='pass')
        self.assertEqual(len(self.events()),2)
        self.assertTrue(self.enclosure()['checks'][0]['declared_ok'])

    def test_inspection_expires_after_8_days(self):
        self.prepare()
        self.inspect()
        self.g.m.advance(8)
        self.assertFalse(self.enclosure()['checks'][0]['declared_ok'])
        self.assertEqual(self.enclosure()['checks'][0]['age_days'],8)

    def test_inspection_valid_at_seven_days(self):
        self.prepare()
        self.inspect()
        self.g.m.advance(7)
        self.assertTrue(self.enclosure()['checks'][0]['declared_ok'])

    def test_record_refresh_on_new_day(self):
        self.prepare()
        self.inspect()
        self.g.m.advance(8)
        self.inspect()
        self.assertTrue(self.enclosure()['checks'][0]['declared_ok'])
        self.assertEqual(len(self.events()),2)

    def test_inspector_termination_invalidates(self):
        self.prepare()
        self.inspect()
        self.state('muldoon',employment='inactive')
        self.assertFalse(self.enclosure()['checks'][0]['declared_ok'])

    def test_inspector_deceased_invalidates(self):
        self.prepare()
        self.inspect()
        self.state('muldoon',alive=False)
        self.assertFalse(self.enclosure()['checks'][0]['declared_ok'])

    def test_no_plan_even_with_inspection_and_security(self):
        self.prepare()
        self.state('dept_security',status='active',head_id='muldoon')
        for check in ('barrier','gate','backup','emergency_access'):
            self.inspect(check)
        self.assertFalse(self.enclosure()['planning_review_ready'])

    def test_no_security_even_with_power_and_checks(self):
        self.prepare()
        self.state('power',status='active')
        grid=PowerGrid(self.g)
        grid.generator('power',300)
        grid.connect('raptor_pen','power',60)
        for check in ('barrier','gate','backup','emergency_access'):
            self.inspect(check)
        self.assertFalse(self.enclosure()['planning_review_ready'])

    def test_planning_ready_never_approves_safety(self):
        self.complete()
        enc=self.enclosure()
        self.assertTrue(enc['planning_review_ready'])
        self.assertFalse(enc['safety_approved'])
        self.assertFalse(enc['actual_containment_verified'])
        self.assertFalse(enc['actual_fence_energized_verified'])
        self.assertFalse(enc['animals_released'])

    def test_overloaded_source_blocks_review(self):
        self.complete()
        PowerGrid(self.g).generator('power',30)
        self.assertFalse(self.enclosure()['planning_review_ready'])
        self.assertFalse(self.enclosure()['planning_capacity_sufficient'])

    def test_inactive_enclosure_blocks_review(self):
        self.complete()
        self.state('raptor_pen',status='building')
        self.assertFalse(self.enclosure()['planning_review_ready'])

    def test_disconnected_enclosure_blocks_review(self):
        self.complete()
        PowerGrid(self.g).disconnect('raptor_pen')
        self.assertFalse(self.enclosure()['planning_review_ready'])

    def test_inactive_generator_blocks_review(self):
        self.complete()
        self.state('power',status='building')
        self.assertFalse(self.enclosure()['planning_review_ready'])

    def test_inspection_audit_preserves_provenance(self):
        self.prepare()
        self.inspect()
        event=self.events()[0]['payload']
        self.assertTrue(event['self_reported'])
        self.assertFalse(event['actual_physical_safety_verified'])
        self.assertEqual(event['inspector_id'],'muldoon')

    def test_inspection_does_not_change_entities(self):
        self.prepare()
        before=self.g.m.snapshot()
        self.inspect()
        self.assertEqual(before,self.g.m.snapshot())

    def test_world_line_isolation(self):
        second=create_scenario(self.store,'second')
        self.prepare()
        self.inspect()
        self.assertEqual(Containment(CommandGateway(self.store,second))
                         .site('nublar')['enclosures'][0]['checks'][0]['result'],None)

    def test_save_reopen_persists_inspection(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'game.db')
            st=WorldStore(path)
            try:
                wid=create_scenario(st,'persist')
                g=CommandGateway(st,wid)
                g.m.hire('muldoon',0,'hire-inspector')
                Containment(g).record('raptor_pen','barrier','pass','muldoon',
                                       'Physical appearance inspection')
            finally:
                st.close()
            st=WorldStore(path)
            try:
                g=CommandGateway(st,wid)
                self.assertTrue(Containment(g).site('nublar')
                                ['enclosures'][0]['checks'][0]['declared_ok'])
            finally:
                st.close()

    def test_inspection_requires_executive_permission(self):
        self.prepare()
        self.state('player',alive=False)
        before=len(self.events())
        with self.assertRaises(ValueError):
            self.inspect()
        self.assertEqual(len(self.events()),before)
