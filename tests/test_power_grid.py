"""Phase 08-02 offline power plan: evidence, safety, isolation, persistence."""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.power_grid import PowerGrid
from jp_core.park_operations import ParkOperations


class PowerGridTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'grid')
        self.g=CommandGateway(self.store,self.wid)
        self.grid=PowerGrid(self.g)

    def state(self,facility_id,**values):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            e=entities[facility_id]
            e['state'].update(values)
            self.g.m.save(e)

    def setup_plan(self,capacity=100,load=40):
        self.grid.generator('power',capacity)
        self.grid.connect('control_room','power',load)
        self.state('power',status='active')
        self.state('control_room',status='active')

    def events(self,kind):
        return [e for e in self.store.get_events(self.wid)
                if e['event_type']==kind]

    def test_initial_read_only_no_tables(self):
        old=self.g.m.conn.total_changes
        result=self.grid.site('nublar')
        self.assertEqual(result['generators'],[])
        self.assertEqual(result['loads'],[])
        self.assertFalse(result['is_plan_complete'])
        self.assertFalse(result['actual_power_verified'])
        self.assertEqual(old,self.g.m.conn.total_changes)
        self.assertFalse(self.grid._exists())

    def test_initial_both_sites_unverified(self):
        overview=self.grid.overview()
        self.assertEqual([x['site_id'] for x in overview['sites']],
                         ['nublar','sorna'])
        self.assertTrue(all(not x['actual_power_verified']
                            for x in overview['sites']))

    def test_register_generator_does_not_build_it(self):
        self.grid.generator('power',100)
        self.assertEqual(self.g.m.snapshot()[1]['power']['state']['status'],
                         'not_built')
        generator=self.grid.site('nublar')['generators'][0]
        self.assertEqual(generator['configured_capacity_kw'],100)
        self.assertFalse(generator['facility_active'])

    def test_unbuilt_source_does_not_power_load(self):
        self.grid.generator('power',100)
        self.grid.connect('control_room','power',40)
        self.state('control_room',status='active')
        load=self.grid.site('nublar')['loads'][0]
        self.assertEqual(load['condition'],'source_inactive_or_missing')
        self.assertFalse(load['planning_capacity_sufficient'])

    def test_sufficient_configured_capacity_after_both_active(self):
        self.setup_plan()
        result=self.grid.site('nublar')
        self.assertTrue(result['is_plan_complete'])
        self.assertEqual(result['configured_capacity_kw'],100)
        self.assertEqual(result['connected_active_demand_kw'],40)
        self.assertEqual(result['generators'][0]['unused_capacity_kw'],60)
        self.assertTrue(result['loads'][0]['planning_capacity_sufficient'])
        self.assertFalse(result['actual_power_verified'])

    def test_equal_load_is_not_overload(self):
        self.setup_plan(capacity=40,load=40)
        self.assertTrue(self.grid.site('nublar')['is_plan_complete'])

    def test_load_exceeds_generator_capacity(self):
        self.setup_plan(capacity=30,load=40)
        result=self.grid.site('nublar')
        self.assertEqual(result['overloaded_source_ids'],['power'])
        self.assertFalse(result['is_plan_complete'])
        self.assertEqual(result['loads'][0]['condition'],'source_overloaded')

    def test_total_loads_overload_even_individually_small(self):
        self.setup_plan(capacity=50,load=30)
        self.grid.connect('visitor_center','power',30)
        self.state('visitor_center',status='active')
        result=self.grid.site('nublar')
        self.assertEqual(result['connected_active_demand_kw'],60)
        self.assertTrue(result['generators'][0]['overloaded'])
        self.assertTrue(all(not x['planning_capacity_sufficient']
                            for x in result['loads']))

    def test_inactive_load_does_not_consume_planned_active_demand(self):
        self.setup_plan(capacity=50,load=40)
        self.grid.connect('visitor_center','power',30)
        result=self.grid.site('nublar')
        self.assertEqual(result['connected_active_demand_kw'],40)
        self.assertEqual(result['generators'][0]['connected_active_demand_kw'],40)
        self.assertFalse(next(x for x in result['loads'] if x['facility_id']==
                              'visitor_center')['planning_capacity_sufficient'])

    def test_generator_becomes_inactive_after_plan(self):
        self.setup_plan()
        self.state('power',status='building')
        self.assertEqual(self.grid.site('nublar')['loads'][0]['condition'],
                         'source_inactive_or_missing')

    def test_connection_idempotent(self):
        self.grid.generator('power',100)
        self.assertEqual(self.grid.generator('power',100)['status'],'unchanged')
        self.grid.connect('control_room','power',40)
        self.assertEqual(self.grid.connect('control_room','power',40)['status'],
                         'unchanged')
        self.assertEqual(len(self.events('park_power_generator_planned')),1)
        self.assertEqual(len(self.events('park_power_load_planned')),1)

    def test_capacity_update_audited(self):
        self.grid.generator('power',100)
        self.grid.generator('power',50)
        self.assertEqual(self.grid.site('nublar')['configured_capacity_kw'],50)
        self.assertEqual(len(self.events('park_power_generator_planned')),2)

    def test_load_update_audited(self):
        self.grid.generator('power',100)
        self.grid.connect('control_room','power',10)
        self.grid.connect('control_room','power',20)
        self.assertEqual(self.grid.site('nublar')['loads'][0]
                         ['configured_demand_kw'],20)
        self.assertEqual(len(self.events('park_power_load_planned')),2)

    def test_disconnect_plan_is_idempotent(self):
        self.grid.generator('power',100)
        self.grid.connect('control_room','power',40)
        self.assertEqual(self.grid.disconnect('control_room')['status'],
                         'disconnected')
        self.assertEqual(self.grid.disconnect('control_room')['status'],
                         'unchanged')
        self.assertEqual(self.grid.site('nublar')['loads'],[])
        self.assertEqual(len(self.events('park_power_load_disconnected')),1)

    def test_cannot_disconnect_generator_via_load_operation(self):
        self.grid.generator('power',100)
        with self.assertRaises(ValueError):
            self.grid.disconnect('power')

    def test_cannot_connect_unconfigured_generator(self):
        with self.assertRaises(ValueError):
            self.grid.connect('control_room','power',10)

    def test_cannot_use_unbuilt_facility_as_generator(self):
        with self.assertRaises(ValueError):
            self.grid.generator('control_room',100)

    def test_cannot_connect_generator_as_load(self):
        self.grid.generator('power',100)
        with self.assertRaises(ValueError):
            self.grid.connect('power','power',10)

    def test_site_must_be_island(self):
        with self.assertRaises(ValueError):
            self.grid.site('research_base')
        with self.assertRaises(ValueError):
            self.grid.generator('lab_initial',100)
        with self.assertRaises(ValueError):
            self.grid.connect('lab_initial','power',10)

    def test_integer_range_validation(self):
        for value in (0,-1,1000001,True,'10',None,2.5):
            with self.assertRaises(ValueError):
                self.grid.generator('power',value)
            with self.assertRaises(ValueError):
                self.grid.connect('control_room','power',value)

    def test_bad_id_validation(self):
        for value in ('',None,True,12,'x'*81):
            with self.assertRaises(ValueError):
                self.grid.generator(value,100)

    def test_generator_requires_real_source_type(self):
        self.store.add_entity(self.wid,'custom_power','facility','Gen',
                              definition={'location_id':'sorna','park_role':'power'},
                              state={'status':'active'})
        self.grid.generator('custom_power',250)
        self.assertEqual(self.grid.site('sorna')['configured_capacity_kw'],250)

    def test_cross_site_connection_blocked(self):
        self.store.add_entity(self.wid,'custom_power','facility','Gen',
                              definition={'location_id':'sorna','park_role':'power'},
                              state={'status':'active'})
        self.grid.generator('custom_power',100)
        with self.assertRaises(ValueError):
            self.grid.connect('control_room','custom_power',30)

    def test_multiple_sites_isolation(self):
        self.store.add_entity(self.wid,'custom_power','facility','Gen',
                              definition={'location_id':'sorna','park_role':'power'},
                              state={'status':'active'})
        self.grid.generator('custom_power',100)
        self.assertEqual(self.grid.site('nublar')['generators'],[])
        self.assertEqual(len(self.grid.site('sorna')['generators']),1)

    def test_cross_world_isolation(self):
        second=create_scenario(self.store,'independent')
        other=PowerGrid(CommandGateway(self.store,second))
        self.setup_plan()
        self.assertEqual(other.site('nublar')['generators'],[])
        self.assertFalse(other.site('nublar')['is_plan_complete'])

    def test_plan_is_readonly_after_configuration(self):
        self.setup_plan()
        changes=self.g.m.conn.total_changes
        events=len(self.store.get_events(self.wid))
        self.grid.site('nublar')
        self.grid.overview()
        self.assertEqual(self.g.m.conn.total_changes,changes)
        self.assertEqual(len(self.store.get_events(self.wid)),events)

    def test_plan_does_not_change_money_or_facility(self):
        before=self.g.m.snapshot()
        self.grid.generator('power',500)
        self.grid.connect('control_room','power',100)
        self.assertEqual(self.g.m.snapshot(),before)
        self.assertFalse(ParkOperations(self.g).site('nublar')
                         ['power_capacity_verified'])

    def test_power_config_persists_across_sqlite_reopen(self):
        with tempfile.TemporaryDirectory() as td:
            db=str(Path(td)/'world.sqlite')
            st=WorldStore(db)
            try:
                wid=create_scenario(st,'persist-grid')
                g=CommandGateway(st,wid)
                pg=PowerGrid(g)
                pg.generator('power',500)
                pg.connect('control_room','power',200)
            finally:
                st.close()
            st=WorldStore(db)
            try:
                pg=PowerGrid(CommandGateway(st,wid))
                self.assertEqual(pg.site('nublar')['configured_capacity_kw'],500)
                self.assertEqual(pg.site('nublar')['loads'][0]
                                 ['configured_demand_kw'],200)
            finally:
                st.close()

    def test_simulation_time_advances_without_auto_switching(self):
        self.setup_plan()
        before=self.grid.site('nublar')
        self.g.m.advance(3)
        after=self.grid.site('nublar')
        self.assertTrue(after['is_plan_complete'])
        self.assertEqual(after['connected_active_demand_kw'],
                         before['connected_active_demand_kw'])
        self.assertFalse(after['automated_switching_enabled'])

    def test_executive_permission_prevents_mutation(self):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            player=entities['player']
            player['state']['alive']=False
            self.g.m.save(player)
        with self.assertRaises(ValueError):
            self.grid.generator('power',100)
        self.assertFalse(self.grid._exists())

    def test_all_updates_have_explicit_audit_provenance(self):
        self.grid.generator('power',100)
        self.grid.connect('control_room','power',30)
        self.grid.disconnect('control_room')
        for name in ('park_power_generator_planned',
                     'park_power_load_planned',
                     'park_power_load_disconnected'):
            events=self.events(name)
            self.assertEqual(len(events),1)
            self.assertTrue(events[0]['payload']['planning_only'])
            self.assertTrue(events[0]['payload']['no_physical_operation'])
            self.assertEqual(events[0]['payload']['api_calls'],0)
