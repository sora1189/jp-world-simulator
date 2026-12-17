"""Phase 08-01 park infrastructure readiness, offline and read-only."""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.park_operations import ParkOperations


class ParkOperationsTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'park')
        self.g=CommandGateway(self.store,self.wid)
        self.park=ParkOperations(self.g)

    def setstate(self,entity_id,**changes):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            obj=entities[entity_id]
            obj['state'].update(changes)
            self.g.m.save(obj)

    def check(self,site,area):
        return next(x for x in self.park.site(site)['checks']
                    if x['area']==area)

    def test_nublar_initially_unbuilt(self):
        result=self.park.site('nublar')
        self.assertEqual(result['status'],'infrastructure_incomplete')
        self.assertFalse(result['power_supply_present'])
        self.assertFalse(result['opening_authorized'])
        self.assertIn('electricity',result['missing_opening_prerequisites'])

    def test_sorna_initially_independent_and_unbuilt(self):
        result=self.park.site('sorna')
        self.assertEqual(result['site_id'],'sorna')
        self.assertFalse(result['infrastructure_prerequisites_met'])
        self.assertFalse(result['opening_authorized'])

    def test_initial_research_base_not_nublar(self):
        result=self.park.site('nublar')
        self.assertFalse(self.check('nublar','research')['ready'])
        self.assertFalse(any(f['entity_id']=='lab_initial'
                             for f in result['facilities']))

    def test_no_power_generation_from_unbuilt_power(self):
        self.assertFalse(self.check('nublar','electricity')['ready'])
        self.assertFalse(self.park.site('nublar')['power_capacity_verified'])

    def test_power_active_enables_supply_only(self):
        self.setstate('power',status='active')
        result=self.park.site('nublar')
        self.assertTrue(self.check('nublar','electricity')['ready'])
        self.assertEqual(self.check('nublar','electricity')['evidence_entities'],
                         ['power'])
        self.assertTrue(result['power_supply_present'])
        self.assertFalse(result['power_capacity_verified'])
        self.assertFalse(result['power_load_verified'])
        self.assertFalse(result['opening_authorized'])

    def test_building_power_is_not_operational(self):
        self.setstate('power',status='building')
        self.assertFalse(self.check('nublar','electricity')['ready'])

    def test_visitor_center_active_not_full_open(self):
        self.setstate('visitor_center',status='active')
        self.assertTrue(self.check('nublar','visitor')['ready'])
        self.assertFalse(self.park.site('nublar')['opening_authorized'])

    def test_control_room_evidence(self):
        self.setstate('control_room',status='active')
        self.assertEqual(self.check('nublar','control')['evidence_entities'],
                         ['control_room'])

    def test_east_dock_supports_logistics(self):
        self.setstate('east_dock',status='active')
        self.assertEqual(self.check('nublar','logistics')['evidence_entities'],
                         ['east_dock'])

    def test_helipad_supports_logistics(self):
        self.setstate('helipad',status='active')
        self.assertEqual(self.check('nublar','logistics')['evidence_entities'],
                         ['helipad'])

    def test_multiple_access_points_sorted(self):
        self.setstate('helipad',status='active')
        self.setstate('east_dock',status='active')
        self.assertEqual(self.check('nublar','logistics')['evidence_entities'],
                         ['east_dock','helipad'])

    def test_raptor_pen_is_not_automatically_safe(self):
        self.setstate('raptor_pen',status='active')
        result=self.park.site('nublar')
        self.assertTrue(self.check('nublar','containment')['ready'])
        self.assertFalse(result['visitor_safety_verified'])
        self.assertFalse(result['animal_welfare_verified'])

    def test_security_department_requires_valid_head(self):
        self.setstate('dept_security',status='active',head_id='muldoon')
        self.assertFalse(self.check('nublar','security')['ready'])
        self.g.m.hire('muldoon',0,'park-audit-hire')
        self.assertTrue(self.check('nublar','security')['ready'])

    def test_security_head_must_be_alive(self):
        self.g.m.hire('muldoon',0,'park-audit-hire')
        self.setstate('dept_security',status='active',head_id='muldoon')
        self.setstate('muldoon',alive=False)
        self.assertFalse(self.check('nublar','security')['ready'])

    def test_read_only_does_not_touch_sqlite(self):
        before_changes=self.g.m.conn.total_changes
        before_events=len(self.store.get_events(self.wid))
        self.park.overview()
        self.park.site('nublar')
        self.assertEqual(self.g.m.conn.total_changes,before_changes)
        self.assertEqual(len(self.store.get_events(self.wid)),before_events)

    def test_offline_report_has_no_ai_or_actions(self):
        result=self.park.overview()
        self.assertEqual(result['api_calls'],0)
        self.assertTrue(result['read_only'])
        self.assertFalse(result['action_executed'])

    def test_only_two_sites(self):
        self.assertEqual([x['site_id'] for x in self.park.overview()['sites']],
                         ['nublar','sorna'])

    def test_reject_bad_site_identifiers(self):
        for value in ('research_base','costa_rica','',None,True,0):
            with self.assertRaises(ValueError):
                self.park.site(value)

    def test_world_lines_are_isolated(self):
        other=create_scenario(self.store,'other')
        other_park=ParkOperations(CommandGateway(self.store,other))
        self.setstate('power',status='active')
        self.assertTrue(self.park.site('nublar')['power_supply_present'])
        self.assertFalse(other_park.site('nublar')['power_supply_present'])

    def test_reopen_persists_authoritative_facility_status(self):
        with tempfile.TemporaryDirectory() as td:
            st=WorldStore(str(Path(td)/'save.sqlite'))
            try:
                wid=create_scenario(st,'persist')
                g=CommandGateway(st,wid)
                _,entities=g.m.snapshot()
                power=entities['power']
                power['state']['status']='active'
                with g.m.transaction():
                    g.m.save(power)
            finally:
                st.close()
            st=WorldStore(str(Path(td)/'save.sqlite'))
            try:
                read=ParkOperations(CommandGateway(st,wid)).site('nublar')
                self.assertTrue(read['power_supply_present'])
                self.assertFalse(read['power_capacity_verified'])
            finally:
                st.close()

    def test_all_infrastructure_still_cannot_open_automatically(self):
        for eid in ('power','control_room','east_dock','raptor_pen',
                    'visitor_center'):
            self.setstate(eid,status='active')
        # Future care site can be represented declaratively without
        # modifying the baseline 1985 scenario.
        self.store.add_entity(self.wid,'medical_station','facility',
                              'Medical Station',definition={'location_id':'nublar',
                                                         'park_role':'care'},
                              state={'status':'active'})
        self.g.m.hire('muldoon',0,'park-hire')
        self.setstate('dept_security',status='active',head_id='muldoon')
        result=self.park.site('nublar')
        self.assertTrue(result['infrastructure_prerequisites_met'])
        self.assertEqual(result['missing_opening_prerequisites'],[])
        self.assertFalse(result['opening_authorized'])
        self.assertFalse(result['visitor_safety_verified'])

    def test_unrecognized_facility_role_not_counted(self):
        self.store.add_entity(self.wid,'gift_store','facility',
                              'Gift shop',definition={'location_id':'nublar',
                                                      'park_role':'retail'},
                              state={'status':'active'})
        self.assertFalse(self.check('nublar','visitor')['ready'])

    def test_user_cannot_open_park_from_report(self):
        self.assertNotIn('open_park',self.park.site('nublar'))
        self.assertFalse(self.park.site('nublar')['opening_authorized'])

    def test_date_tracks_authoritative_world_clock(self):
        self.g.m.advance(3)
        self.assertEqual(self.park.site('nublar')['date'],'1985-01-04')
        self.assertEqual(self.park.overview()['date'],'1985-01-04')
