"""07-12 complete offline regression for causal world incident observations."""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.world_incidents import WorldIncidents


class WorldIncidentTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'incident-test')
        self.g=CommandGateway(self.store,self.world)
        self.engine=WorldIncidents(self.g)

    def events(self,kind):
        return [e for e in self.store.get_events(self.world)
                if e['event_type']==kind]

    def incident(self,rule,subject=None):
        items=self.engine.status()['incidents']
        found=[x for x in items if x['rule_id']==rule
               and (subject is None or x['subject_id']==subject)]
        return found[0] if found else None

    def alter(self,entity_id,changes):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            entity=entities[entity_id]
            entity['state'].update(changes)
            self.g.m.save(entity)

    def test_default_off_keeps_game_unchanged(self):
        self.assertFalse(self.engine.enabled())
        self.assertEqual(self.engine.status()['incidents'],[])
        self.g.m.advance(2)
        self.assertEqual(self.events('world_incident_opened'),[])
        self.assertEqual(self.events('world_incident_daily_cycle'),[])
        self.assertFalse(self.engine.enabled())

    def test_setting_opt_in_is_idempotent(self):
        self.assertFalse(self.engine.set_enabled(False)['enabled'])
        self.assertTrue(self.engine.set_enabled(True)['enabled'])
        self.assertTrue(self.engine.set_enabled(True)['enabled'])
        self.assertFalse(self.engine.set_enabled(False)['enabled'])
        self.assertEqual(len(self.events('world_incident_setting')),2)

    def test_first_day_security_gap_is_state_caused(self):
        self.engine.set_enabled(True)
        before=self.g.m.snapshot()
        result=self.g.m.advance(1)
        self.assertEqual(result['advanced_days'],1)
        gap=self.incident('security_coverage_gap','ingen')
        self.assertEqual(gap['status'],'open')
        self.assertEqual(gap['evidence']['active_facilities'],['lab_initial'])
        self.assertFalse(gap['evidence']['department_operational'])
        self.assertEqual(gap['opened_date'],'1985-01-02')
        self.assertEqual(len(self.events('world_incident_opened')),1)
        self.assertEqual(self.g.m.snapshot()[1]['lab_initial']['state'],
                         before[1]['lab_initial']['state'])

    def test_manual_repeat_tick_same_game_day_is_idempotent(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        before=len(self.store.get_events(self.world))
        self.assertEqual(self.engine.tick()['status'],'unchanged')
        self.assertEqual(len(self.store.get_events(self.world)),before)

    def test_no_daily_event_when_disabled(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.engine.set_enabled(False)
        before=len(self.events('world_incident_daily_cycle'))
        self.g.m.advance(2)
        self.assertEqual(len(self.events('world_incident_daily_cycle')),before)
        self.assertEqual(self.incident('security_coverage_gap')['status'],'open')

    def test_reenable_does_not_backfill_dormant_days(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.engine.set_enabled(False)
        self.g.m.advance(3)
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(len(self.events('world_incident_daily_cycle')),2)
        self.assertEqual(len(self.events('world_incident_opened')),1)

    def test_security_gap_clears_with_valid_active_department_head(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'security-leader')
        self.g.m.appoint('muldoon','dept_security') if False else None
        # A not-yet-established department must first be explicitly prepared.
        self.alter('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        gap=self.incident('security_coverage_gap')
        self.assertEqual(gap['status'],'resolved')
        self.assertEqual(gap['resolved_date'],'1985-01-03')
        self.assertEqual(len(self.events('world_incident_resolved')),1)

    def test_invalid_head_cannot_clear_security_gap(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.alter('dept_security',{'status':'active','head_id':'muldoon'})
        self.g.m.advance(1)
        self.assertEqual(self.incident('security_coverage_gap')['status'],'open')

    def test_reopened_incident_increments_occurrence(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'security-leader')
        self.alter('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        self.alter('dept_security',{'status':'preparing'})
        self.g.m.advance(1)
        gap=self.incident('security_coverage_gap')
        self.assertEqual(gap['status'],'open')
        self.assertEqual(gap['occurrences'],2)
        self.assertEqual(len(self.events('world_incident_opened')),2)
        self.assertEqual(len(self.events('world_incident_resolved')),1)

    def test_escalation_after_seven_unresolved_days(self):
        self.engine.set_enabled(True)
        self.g.m.advance(8)
        gap=self.incident('security_coverage_gap')
        self.assertEqual(gap['severity'],2)
        self.assertEqual(len(self.events('world_incident_escalated')),1)
        self.assertEqual(self.events('world_incident_escalated')[0]
                         ['payload']['previous_severity'],1)

    def test_no_duplicate_escalation_when_severity_unchanged(self):
        self.engine.set_enabled(True)
        self.g.m.advance(15)
        self.assertEqual(self.incident('security_coverage_gap')['severity'],2)
        self.assertEqual(len(self.events('world_incident_escalated')),1)

    def test_long_running_incident_can_reach_severity_three(self):
        self.engine.set_enabled(True)
        self.g.m.advance(31)
        self.assertEqual(self.incident('security_coverage_gap')['severity'],3)
        self.assertEqual([e['payload']['severity'] for e in
                          self.events('world_incident_escalated') if
                          e['payload']['rule_id']=='security_coverage_gap'],[2,3])

    def test_facility_maintenance_after_thirty_active_days(self):
        self.engine.set_enabled(True)
        self.g.m.advance(29)
        self.assertIsNone(self.incident('maintenance_review_due','lab_initial'))
        self.g.m.advance(1)
        maintenance=self.incident('maintenance_review_due','lab_initial')
        self.assertEqual(maintenance['status'],'open')
        self.assertEqual(maintenance['evidence']['active_days'],30)
        self.assertEqual(maintenance['evidence']['inspection_interval_days'],30)
        self.assertNotIn('damaged',self.g.m.snapshot()[1]['lab_initial']['state'])

    def test_new_facility_activation_not_assumed_old(self):
        self.engine.set_enabled(True)
        self.alter('visitor_center',{'status':'active'})
        self.alter('nublar',{'land_rights':'owned'})
        self.g.m.advance(1)
        # This test setup has no project_completed event; activation falls
        # back to scenario date, so no due maintenance after just one day.
        self.assertIsNone(self.incident('maintenance_review_due','visitor_center'))

    def test_explicit_storm_state_only_and_autoresolve(self):
        self.engine.set_enabled(True)
        self.alter('research_base',{'weather_condition':'storm'})
        self.g.m.advance(1)
        inc=self.incident('storm_exposure','research_base')
        self.assertEqual(inc['status'],'open')
        self.assertEqual(inc['evidence']['source'],'explicit_world_state')
        self.assertEqual(inc['evidence']['active_facilities'],['lab_initial'])
        self.alter('research_base',{'weather_condition':'clear'})
        self.g.m.advance(1)
        self.assertEqual(self.incident('storm_exposure')['status'],'resolved')

    def test_no_storm_without_explicit_weather(self):
        self.engine.set_enabled(True)
        self.g.m.advance(40)
        self.assertIsNone(self.incident('storm_exposure'))

    def test_research_supply_pressure_from_remaining_inventory(self):
        self.engine.set_enabled(True)
        self.g.m.start_project('research_specimen',10,0,1,2)
        self.alter('ingen',{'inventory':{'lab_supplies':4}})
        self.g.m.advance(1)
        inc=self.incident('research_supply_pressure','research_specimen')
        self.assertEqual(inc['status'],'open')
        self.assertEqual(inc['evidence']['current_units'],2)
        self.assertEqual(inc['evidence']['daily_units'],2)
        self.assertEqual(inc['evidence']['days_of_cover'],1)
        self.assertEqual(self.g.m.snapshot()[1]['research_specimen']['state']['status'],
                         'running')

    def test_cash_warning_caused_by_low_cash_without_auto_payment(self):
        self.engine.set_enabled(True)
        self.alter('ingen',{'cash_cents':1500000})
        self.g.m.advance(1)
        inc=self.incident('cash_runway_pressure','ingen')
        self.assertEqual(inc['status'],'open')
        self.assertLess(inc['evidence']['estimated_days_cover'],14)
        self.assertTrue(self.g.m.snapshot()[1]['ingen']['state']['cash_cents']>0)

    def test_continuing_incident_evidence_updates_without_duplicate_open(self):
        self.engine.set_enabled(True)
        self.alter('ingen',{'cash_cents':1500000})
        self.g.m.advance(1)
        first=self.incident('cash_runway_pressure')['evidence']['cash_cents']
        self.g.m.advance(1)
        current=self.incident('cash_runway_pressure')['evidence']['cash_cents']
        self.assertLess(current,first)
        self.assertEqual(self.incident('cash_runway_pressure')['opened_date'],
                         '1985-01-02')
        self.assertEqual(len([e for e in self.events('world_incident_opened')
                              if e['payload']['rule_id']=='cash_runway_pressure']),1)

    def test_acknowledgement_is_not_repair_and_is_idempotent(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        ack=self.engine.acknowledge('security_coverage_gap','ingen')
        self.assertEqual(ack['status'],'acknowledged')
        self.assertEqual(self.engine.acknowledge('security_coverage_gap','ingen')
                         ['status'],'unchanged')
        self.assertEqual(self.incident('security_coverage_gap')['status'],'open')
        self.assertEqual(self.incident('security_coverage_gap')['acknowledged'],1)
        self.assertEqual(len(self.events('world_incident_acknowledged')),1)

    def test_invalid_acknowledgement_or_input_rejected(self):
        for enabled in (1,'true',None):
            with self.assertRaises(ValueError):
                self.engine.set_enabled(enabled)
        for limit in (0,101,True,'5'):
            with self.assertRaises(ValueError):
                self.engine.status(limit)
            with self.assertRaises(ValueError):
                self.engine.history(limit)
        for pair in (('', 'ingen'),('security_coverage_gap',''),
                     (None,'ingen'),('x'*81,'ingen')):
            with self.assertRaises(ValueError):
                self.engine.acknowledge(*pair)
        with self.assertRaises(ValueError):
            self.engine.acknowledge('security_coverage_gap','ingen')

    def test_history_is_world_scoped(self):
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        second=CommandGateway(self.store,create_scenario(self.store,'another'))
        self.assertFalse(WorldIncidents(second).enabled())
        self.assertEqual(WorldIncidents(second).history(),[])
        self.assertEqual(WorldIncidents(second).status()['incidents'],[])
        self.assertEqual(self.engine.history()[0]['event_type'],
                         'world_incident_opened')

    def test_persistence_after_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=str(Path(tmp)/'world.db')
            store=WorldStore(db)
            try:
                world=create_scenario(store,'persistent')
                g=CommandGateway(store,world)
                incident=WorldIncidents(g)
                incident.set_enabled(True)
                g.m.advance(1)
                incident.acknowledge('security_coverage_gap','ingen')
            finally:
                store.close()
            store=WorldStore(db)
            try:
                g=CommandGateway(store,world)
                incident=WorldIncidents(g)
                self.assertTrue(incident.enabled())
                self.assertEqual(incident.status()['incidents'][0]['acknowledged'],1)
                self.assertEqual(len(incident.history()),2)
                g.m.advance(1)
                self.assertEqual(len(incident.history()),2)
            finally:
                store.close()

    def test_blocked_time_advance_does_not_open_incidents(self):
        self.engine.set_enabled(True)
        self.g.m.start_project('research_specimen',10,0,1,2)
        result=self.g.m.advance(1)
        self.assertEqual(result['advanced_days'],0)
        self.assertEqual(result['stop_reason'],'insufficient_resources')
        self.assertEqual(self.events('world_incident_opened'),[])
        self.assertEqual(self.events('world_incident_daily_cycle'),[])

    def test_world_state_not_modified_by_incident_processing(self):
        self.engine.set_enabled(True)
        original=self.g.m.snapshot()[1]
        self.g.m.advance(1)
        current=self.g.m.snapshot()[1]
        self.assertEqual(current['lab_initial']['state'],original['lab_initial']['state'])
        self.assertEqual(current['dept_security']['state'],original['dept_security']['state'])
        self.assertEqual(current['research_specimen']['state'],original['research_specimen']['state'])
        self.assertEqual(len(self.events('world_incident_opened')),1)
        self.assertTrue(all(not e['payload']['action_executed']
                            for e in self.events('world_incident_opened')))

    def test_status_history_do_not_mutate_or_create_tables(self):
        before={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(self.engine.status()['incidents'],[])
        self.assertEqual(self.engine.history(),[])
        after={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(before,after)
