"""07-13: causal implications, world-scoped history and nonexecuting branches."""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.world_incidents import WorldIncidents
from jp_core.causal_history import CausalHistory


class CausalHistoryTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'causal-test')
        self.g=CommandGateway(self.store,self.world)
        self.incidents=WorldIncidents(self.g)
        self.engine=CausalHistory(self.g)

    def events(self,kind):
        return [e for e in self.store.get_events(self.world)
                if e['event_type']==kind]

    def arcs(self):
        return self.engine.status()['arcs']

    def change(self,entity_id,changes):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            entity=entities[entity_id]
            entity['state'].update(changes)
            self.g.m.save(entity)

    def enable(self):
        self.incidents.set_enabled(True)
        self.engine.set_enabled(True)

    def test_default_off_does_not_change_world(self):
        self.assertFalse(self.engine.enabled())
        self.assertFalse(self.incidents.enabled())
        before=self.g.m.snapshot()[1]
        self.g.m.advance(2)
        self.assertEqual(self.arcs(),[])
        self.assertEqual(self.events('causal_history_daily_cycle'),[])
        self.assertEqual(self.g.m.snapshot()[1]['lab_initial']['state'],
                         before['lab_initial']['state'])

    def test_causal_on_never_activates_incident_engine(self):
        self.engine.set_enabled(True)
        self.g.m.advance(3)
        self.assertFalse(self.incidents.enabled())
        self.assertEqual(self.arcs(),[])
        self.assertEqual(self.events('causal_history_daily_cycle'),[])

    def test_settings_idempotent(self):
        self.assertFalse(self.engine.set_enabled(False)['enabled'])
        self.assertTrue(self.engine.set_enabled(True)['enabled'])
        self.assertTrue(self.engine.set_enabled(True)['enabled'])
        self.assertFalse(self.engine.set_enabled(False)['enabled'])
        self.assertEqual(len(self.events('causal_history_setting')),2)

    def test_security_gap_opens_causal_arc_with_real_parent(self):
        self.enable()
        self.g.m.advance(1)
        arc=self.arcs()[0]
        self.assertEqual(arc['rule_id'],'security_coverage_gap')
        self.assertEqual(arc['implication'],'security_review_required')
        self.assertEqual(arc['status'],'watch')
        roots=[e for e in self.g.m.conn.execute(
            """SELECT id FROM events WHERE world_id=?
               AND event_type='world_incident_opened'""",(self.world,))]
        self.assertEqual(arc['root_event_id'],roots[0]['id'])
        observed=self.events('causal_implication_observed')
        self.assertEqual(len(observed),1)
        self.assertEqual(observed[0]['payload']['parent_event_id'],roots[0]['id'])

    def test_two_day_delay_then_review_due(self):
        self.enable()
        self.g.m.advance(2)
        self.assertEqual(self.arcs()[0]['status'],'watch')
        self.g.m.advance(1)
        self.assertEqual(self.arcs()[0]['status'],'review_due')
        self.assertEqual(len(self.events('causal_consequence_review_due')),1)
        self.assertEqual(len(self.events('causal_implication_observed')),1)

    def test_review_due_never_doubles(self):
        self.enable()
        self.g.m.advance(10)
        self.assertEqual(len(self.events('causal_consequence_review_due')),1)
        self.assertEqual(len(self.events('causal_implication_observed')),1)

    def test_manual_tick_same_day_idempotent(self):
        self.enable()
        self.g.m.advance(3)
        before=len(self.store.get_events(self.world))
        self.assertEqual(self.engine.tick()['status'],'unchanged')
        self.assertEqual(len(self.store.get_events(self.world)),before)

    def test_resolution_links_to_real_incident_resolution(self):
        self.enable()
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'safety-head')
        self.change('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        arc=self.arcs()[0]
        self.assertEqual(arc['status'],'closed')
        self.assertIsNotNone(arc['resolution_event_id'])
        resolution_id=self.g.m.conn.execute("""SELECT id FROM events
            WHERE world_id=? AND event_type='world_incident_resolved'""",
            (self.world,)).fetchone()['id']
        self.assertEqual(arc['resolution_event_id'],resolution_id)
        self.assertEqual(self.events('causal_arc_closed')[0]
                         ['payload']['parent_event_id'],resolution_id)

    def test_resolution_before_review_due_never_promotes(self):
        self.enable()
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'safety-head')
        self.change('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        self.assertEqual(self.arcs()[0]['status'],'closed')
        self.assertEqual(self.events('causal_consequence_review_due'),[])

    def test_recurrence_yields_separate_arcs(self):
        self.enable()
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'safety-head')
        self.change('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        self.change('dept_security',{'status':'preparing'})
        self.g.m.advance(1)
        arcs=sorted(self.arcs(),key=lambda a:a['occurrence'])
        self.assertEqual([a['occurrence'] for a in arcs],[1,2])
        self.assertEqual([a['status'] for a in arcs],['closed','watch'])
        self.assertNotEqual(arcs[0]['root_event_id'],arcs[1]['root_event_id'])

    def test_choose_monitor_is_only_narrative_choice(self):
        self.enable()
        self.g.m.advance(1)
        before=self.g.m.snapshot()
        answer=self.engine.choose('security_coverage_gap','ingen',1,'monitor')
        self.assertEqual(answer['status'],'recorded')
        self.assertFalse(answer['action_executed'])
        self.assertEqual(self.g.m.snapshot(),before)
        self.assertEqual(self.arcs()[0]['choice'],'monitor')
        self.assertEqual(self.arcs()[0]['choice_event_id'],answer['choice_event_id'])

    def test_choose_priority_has_distinct_recorded_history(self):
        self.enable()
        self.g.m.advance(1)
        result=self.engine.choose('security_coverage_gap','ingen',1,
                                  'prioritize_review')
        self.assertEqual(result['status'],'recorded')
        self.assertEqual(self.arcs()[0]['choice'],'prioritize_review')
        recorded=self.events('causal_history_choice_recorded')
        self.assertEqual(recorded[0]['payload']['meaning'],
                         'record_executive_review_priority')
        self.assertFalse(recorded[0]['payload']['action_executed'])

    def test_same_choice_idempotent_and_conflict_rejected(self):
        self.enable()
        self.g.m.advance(1)
        self.engine.choose('security_coverage_gap','ingen',1,'monitor')
        self.assertEqual(self.engine.choose('security_coverage_gap','ingen',1,
                         'monitor')['status'],'unchanged')
        with self.assertRaises(ValueError):
            self.engine.choose('security_coverage_gap','ingen',1,
                               'prioritize_review')
        self.assertEqual(len(self.events('causal_history_choice_recorded')),1)

    def test_close_does_not_allow_rewriting_choice(self):
        self.enable()
        self.g.m.advance(1)
        self.g.m.hire('muldoon',0,'safety-head')
        self.change('dept_security',{'status':'preparing'})
        self.g.m.appoint('muldoon','dept_security')
        self.g.m.advance(1)
        with self.assertRaises(ValueError):
            self.engine.choose('security_coverage_gap','ingen',1,'monitor')

    def test_paths_preview_is_readonly(self):
        self.enable()
        self.g.m.advance(1)
        before=len(self.store.get_events(self.world))
        paths=self.engine.branches('security_coverage_gap','ingen',1)
        self.assertEqual(len(paths['paths']),2)
        self.assertFalse(paths['is_playable_world_fork'])
        self.assertIsNone(paths['selected'])
        self.assertTrue(all(p['hypothetical'] for p in paths['paths']))
        self.assertEqual(len(self.store.get_events(self.world)),before)

    def test_paths_mark_selected_and_actual_outcome(self):
        self.enable()
        self.g.m.advance(1)
        self.engine.choose('security_coverage_gap','ingen',1,'monitor')
        paths=self.engine.branches('security_coverage_gap','ingen',1)
        self.assertEqual(paths['selected'],'monitor')
        self.assertEqual(paths['actual_outcome'],'pending')
        selected=next(p for p in paths['paths'] if p['choice']=='monitor')
        self.assertFalse(selected['hypothetical'])
        self.assertTrue(next(p for p in paths['paths']
                             if p['choice']=='prioritize_review')['hypothetical'])

    def test_no_retroactive_arc_from_before_optin(self):
        self.incidents.set_enabled(True)
        self.g.m.advance(4)
        self.assertEqual(len(self.events('world_incident_opened')),1)
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(self.arcs(),[])
        self.assertEqual(self.events('causal_implication_observed'),[])

    def test_engine_off_stops_new_arcs(self):
        self.enable()
        self.g.m.advance(1)
        self.engine.set_enabled(False)
        before=len(self.events('causal_history_daily_cycle'))
        self.g.m.advance(3)
        self.assertEqual(len(self.events('causal_history_daily_cycle')),before)

    def test_engine_on_after_pause_only_new_roots(self):
        self.enable()
        self.g.m.advance(1)
        self.engine.set_enabled(False)
        self.change('research_base',{'weather_condition':'storm'})
        self.g.m.advance(1)
        self.engine.set_enabled(True)
        self.g.m.advance(1)
        self.assertEqual(len(self.arcs()),1)
        self.assertEqual(self.arcs()[0]['rule_id'],'security_coverage_gap')

    def test_incident_engine_off_no_causal_processing(self):
        self.enable()
        self.g.m.advance(1)
        self.incidents.set_enabled(False)
        before=len(self.events('causal_history_daily_cycle'))
        self.g.m.advance(2)
        self.assertEqual(len(self.events('causal_history_daily_cycle')),before)

    def test_explicit_storm_causal_review_without_weather_fabrication(self):
        self.enable()
        self.change('research_base',{'weather_condition':'storm'})
        self.g.m.advance(1)
        storm=next(a for a in self.arcs() if a['rule_id']=='storm_exposure')
        self.assertEqual(storm['subject_id'],'research_base')
        self.assertEqual(storm['implication'],'weather_response_review')
        self.assertEqual(self.g.m.snapshot()[1]['research_base']
                         ['state']['weather_condition'],'storm')

    def test_chains_have_no_infinite_recursive_opening(self):
        self.enable()
        self.g.m.advance(15)
        self.assertEqual(len(self.events('causal_implication_observed')),1)
        self.assertEqual(len(self.events('causal_consequence_review_due')),1)
        self.assertEqual(len(self.events('causal_arc_closed')),0)

    def test_timeline_has_parent_ids_and_is_world_scoped(self):
        self.enable()
        self.g.m.advance(3)
        timeline=self.engine.timeline()
        self.assertEqual(timeline[0]['event_type'],
                         'causal_consequence_review_due')
        self.assertGreater(timeline[0]['payload']['parent_event_id'],0)
        self.assertEqual(self.engine.timeline(limit=1)[0],timeline[0])
        other=CommandGateway(self.store,create_scenario(self.store,'independent'))
        self.assertEqual(CausalHistory(other).timeline(),[])
        self.assertEqual(CausalHistory(other).status()['arcs'],[])

    def test_invalid_inputs_cannot_modify_events(self):
        self.enable()
        self.g.m.advance(1)
        before=len(self.store.get_events(self.world))
        for item in (0,101,True,None,'5'):
            with self.assertRaises(ValueError):
                self.engine.status(item)
            with self.assertRaises(ValueError):
                self.engine.timeline(item)
        for value in (1,None,'yes'):
            with self.assertRaises(ValueError):
                self.engine.set_enabled(value)
        for args in (('','ingen',1,'monitor'),
                     ('security_coverage_gap','ingen',True,'monitor'),
                     ('security_coverage_gap','ingen',1,'repair'),
                     ('security_coverage_gap','ingen',0,'monitor'),
                     ('security_coverage_gap','ingen',1,None),
                     ('x'*81,'ingen',1,'monitor')):
            with self.assertRaises(ValueError):
                self.engine.choose(*args)
        self.assertEqual(len(self.store.get_events(self.world)),before)

    def test_no_new_tables_for_readonly_calls(self):
        before={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(self.engine.status()['arcs'],[])
        self.assertEqual(self.engine.timeline(),[])
        after={r['name'] for r in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertEqual(before,after)

    def test_persist_choices_and_arcs_across_database_reopen(self):
        with tempfile.TemporaryDirectory() as td:
            db=str(Path(td)/'world.db')
            st=WorldStore(db)
            try:
                wid=create_scenario(st,'persist')
                ga=CommandGateway(st,wid)
                WorldIncidents(ga).set_enabled(True)
                ca=CausalHistory(ga)
                ca.set_enabled(True)
                ga.m.advance(3)
                ca.choose('security_coverage_gap','ingen',1,
                          'prioritize_review')
            finally:
                st.close()
            st=WorldStore(db)
            try:
                ga=CommandGateway(st,wid)
                ca=CausalHistory(ga)
                self.assertTrue(ca.enabled())
                self.assertEqual(ca.status()['arcs'][0]['choice'],
                                 'prioritize_review')
                self.assertEqual(ca.status()['arcs'][0]['status'],'review_due')
                before=len(ca.timeline())
                ga.m.advance(1)
                self.assertEqual(len(ca.timeline()),before)
            finally:
                st.close()

    def test_no_incident_when_advance_blocked(self):
        self.enable()
        self.g.m.start_project('research_specimen',10,0,1,2)
        result=self.g.m.advance(1)
        self.assertEqual(result['advanced_days'],0)
        self.assertEqual(self.arcs(),[])
        self.assertEqual(self.events('causal_history_daily_cycle'),[])

    def test_different_choices_do_not_change_economy(self):
        self.enable()
        self.g.m.advance(1)
        company_before=self.g.m.snapshot()[1]['ingen']['state'].copy()
        self.engine.choose('security_coverage_gap','ingen',1,'prioritize_review')
        company_after=self.g.m.snapshot()[1]['ingen']['state']
        self.assertEqual(company_before,company_after)
        self.assertEqual(self.events('cash_transaction'),[])

    def test_actual_timeline_has_distinct_world_decision_choice(self):
        self.enable()
        self.g.m.advance(1)
        self.engine.choose('security_coverage_gap','ingen',1,'monitor')
        result=self.engine.timeline()
        self.assertEqual(result[0]['event_type'],'causal_history_choice_recorded')
        self.assertEqual(result[0]['payload']['choice'],'monitor')
        self.assertEqual(result[0]['payload']['parent_event_id'],
                         self.arcs()[0]['root_event_id'])
