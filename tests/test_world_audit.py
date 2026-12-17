"""Phase 07-14 integration and integrity regression (offline, no real saves)."""
import json
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.world_incidents import WorldIncidents
from jp_core.causal_history import CausalHistory
from jp_core.world_audit import WorldAudit


class WorldAuditTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'audit-world')
        self.g=CommandGateway(self.store,self.world)
        self.audit=WorldAudit(self.g)

    def engines(self):
        WorldIncidents(self.g).set_enabled(True)
        CausalHistory(self.g).set_enabled(True)

    def change(self,entity_id,values):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[entity_id]
            e['state'].update(values)
            self.g.m.save(e)

    def test_fresh_world_pass(self):
        report=self.audit.run()
        self.assertEqual(report['status'],'pass')
        self.assertEqual(report['events_examined'],1)
        self.assertTrue(report['read_only'])

    def test_default_off_long_run_no_incident_tables(self):
        r=self.g.m.advance(90)
        self.assertEqual(r['advanced_days'],90)
        self.assertEqual(self.audit.run()['status'],'pass')
        tables={x['name'] for x in self.g.m.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertNotIn('causal_story_arcs',tables)
        self.assertNotIn('world_incidents',tables)

    def test_one_year_running_incidents_and_causes(self):
        self.engines()
        r=self.g.m.advance(365)
        self.assertEqual(r['advanced_days'],365)
        audit=self.audit.run()
        self.assertEqual(audit['status'],'pass',audit['findings'])
        self.assertEqual(len(CausalHistory(self.g).status()['arcs']),2)
        self.assertEqual(len([x for x in self.store.get_events(self.world)
                             if x['event_type']=='causal_history_daily_cycle']),365)
        self.assertEqual(len([x for x in self.store.get_events(self.world)
                             if x['event_type']=='world_incident_daily_cycle']),365)

    def test_split_advances_match_one_call_on_world_state(self):
        second=create_scenario(self.store,'parallel')
        ga=CommandGateway(self.store,second)
        WorldIncidents(self.g).set_enabled(True)
        CausalHistory(self.g).set_enabled(True)
        WorldIncidents(ga).set_enabled(True)
        CausalHistory(ga).set_enabled(True)
        self.g.m.advance(90)
        for _ in range(9):
            ga.m.advance(10)
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state'],
                         ga.m.snapshot()[1]['ingen']['state'])
        self.assertEqual(self.g.context()['date'],ga.context()['date'])
        self.assertEqual(
            [(a['rule_id'],a['subject_id'],a['occurrence'],a['status'],a['choice'])
             for a in CausalHistory(self.g).status()['arcs']],
            [(a['rule_id'],a['subject_id'],a['occurrence'],a['status'],a['choice'])
             for a in CausalHistory(ga).status()['arcs']])
        self.assertEqual(self.audit.run()['status'],'pass')
        self.assertEqual(WorldAudit(ga).run()['status'],'pass')

    def test_replay_stable_event_sequences_ignoring_global_ids(self):
        other=create_scenario(self.store,'second')
        go=CommandGateway(self.store,other)
        for g in (self.g,go):
            WorldIncidents(g).set_enabled(True)
            CausalHistory(g).set_enabled(True)
            g.m.advance(7)
        def signature(g):
            return [(x['game_date'],x['event_type'],
                     {k:v for k,v in x['payload'].items()
                      if k not in ('parent_event_id','root_event_id')})
                    for x in g.m.store.get_events(g.m.world_id)]
        self.assertEqual(signature(self.g),signature(go))

    def test_readonly_audit_is_nonmutating(self):
        self.engines()
        self.g.m.advance(3)
        conn=self.g.m.conn
        before=conn.total_changes
        existing=len(self.store.get_events(self.world))
        self.assertEqual(self.audit.run()['status'],'pass')
        self.assertEqual(self.audit.run()['status'],'pass')
        self.assertEqual(conn.total_changes,before)
        self.assertEqual(len(self.store.get_events(self.world)),existing)

    def test_invalid_limits_rejected(self):
        for value in (0,1001,True,None,'10'):
            with self.assertRaises(ValueError):
                self.audit.run(value)

    def test_cash_negative_is_detected(self):
        self.change('ingen',{'cash_cents':-1})
        codes=[x['code'] for x in self.audit.run()['findings']]
        self.assertIn('invalid_cash',codes)

    def test_invalid_inventory_is_detected(self):
        self.change('ingen',{'inventory':{'lab_supplies':-5}})
        self.assertIn('invalid_inventory',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_overallocated_project_seats_detected(self):
        self.change('ingen',{'staff_count':2})
        self.change('research_specimen',{'status':'running',
                    'assigned_staff':3,'progress':11})
        self.assertIn('project_seat_overallocation',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_invalid_project_progress_detected(self):
        self.change('research_specimen',{'status':'running',
                    'assigned_staff':1,'progress':110})
        self.assertIn('invalid_project_progress',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_duplicate_accounting_detected(self):
        self.g.m.advance(1)
        with self.g.m.transaction():
            self.g.m.event(self.g.context()['date'],'daily_accounting',
                           {'total_cents':0})
        self.assertIn('duplicate_daily_accounting',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_duplicate_incident_cycle_detected(self):
        self.engines()
        self.g.m.advance(1)
        with self.g.m.transaction():
            self.g.m.event(self.g.context()['date'],
                           'world_incident_daily_cycle',{'opened':0})
        self.assertIn('duplicate_daily_cycle',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_duplicate_causal_cycle_detected(self):
        self.engines()
        self.g.m.advance(1)
        with self.g.m.transaction():
            self.g.m.event(self.g.context()['date'],
                           'causal_history_daily_cycle',{'created':0})
        self.assertIn('duplicate_daily_cycle',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_future_dated_event_detected(self):
        with self.g.m.transaction():
            self.g.m.event('2085-01-01','test_fake_future',{})
        self.assertIn('invalid_event_date',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_invalid_causal_parent_detected(self):
        self.engines()
        self.g.m.advance(1)
        with self.g.m.transaction():
            self.g.m.event(self.g.context()['date'],
                           'causal_history_choice_recorded',
                           {'parent_event_id':999999,'choice':'monitor'})
        self.assertIn('invalid_causal_parent',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_causal_parent_must_be_correct_event_type(self):
        self.engines()
        self.g.m.advance(1)
        with self.g.m.transaction():
            self.g.m.event(self.g.context()['date'],
                           'causal_implication_observed',
                           {'parent_event_id':1})
        self.assertIn('causal_root_not_incident',
                      [x['code'] for x in self.audit.run()['findings']])

    def test_arc_resolution_and_choice_references_verified(self):
        self.engines()
        self.g.m.advance(1)
        arc=CausalHistory(self.g).status()['arcs'][0]
        foreign=create_scenario(self.store,'cross-world')
        other=CommandGateway(self.store,foreign)
        with other.m.transaction():
            other.m.event(other.context()['date'],'causal_history_choice_recorded',
                          {'choice':'monitor'})
            choice_id=other.m.conn.execute(
                "SELECT last_insert_rowid()").fetchone()[0]
            other.m.event(other.context()['date'],'world_incident_resolved',
                          {'rule_id':'security_coverage_gap'})
            resolution_id=other.m.conn.execute(
                "SELECT last_insert_rowid()").fetchone()[0]
        # Valid SQLite FK IDs, but their events belong to a *different*
        # world. The world-scoped auditor must reject these references.
        with self.g.m.transaction():
            self.g.m.conn.execute("""UPDATE causal_story_arcs
                SET choice_event_id=?,status='closed',resolution_event_id=?
                WHERE world_id=? AND rule_id=? AND subject_id=? AND occurrence=?""",
                (choice_id,resolution_id,self.world,arc['rule_id'],
                 arc['subject_id'],arc['occurrence']))
        codes=[x['code'] for x in self.audit.run()['findings']]
        self.assertIn('arc_missing_resolution',codes)
        self.assertIn('arc_missing_choice',codes)

    def test_bounded_findings(self):
        self.change('ingen',{'cash_cents':-10,'staff_count':0,
                             'inventory':{'lab_supplies':-1}})
        r=self.audit.run(max_findings=2)
        self.assertEqual(len(r['findings']),2)
        self.assertEqual(r['status'],'findings')

    def test_cross_world_separation_of_audit(self):
        self.engines()
        self.g.m.advance(3)
        other=create_scenario(self.store,'isolated')
        go=CommandGateway(self.store,other)
        with self.g.m.transaction():
            self.g.m.event('2085-01-01','broken',{})
        self.assertEqual(self.audit.run()['status'],'findings')
        self.assertEqual(WorldAudit(go).run()['status'],'pass')

    def test_atomic_rollback_on_later_day_hook_failure(self):
        self.engines()
        day=self.g.context()['date']
        cash=self.g.context()['cash_cents']
        before=len(self.store.get_events(self.world))
        original=self.g.m.after_day
        def fail_hook():
            original()
            raise RuntimeError('injected test exception after all hooks')
        self.g.m.after_day=fail_hook
        with self.assertRaises(RuntimeError):
            self.g.m.advance(1)
        self.assertEqual(self.g.context()['date'],day)
        self.assertEqual(self.g.context()['cash_cents'],cash)
        self.assertEqual(len(self.store.get_events(self.world)),before)
        self.assertEqual(self.audit.run()['status'],'pass')

    def test_blocked_day_keeps_causal_events_unchanged(self):
        self.engines()
        self.g.m.start_project('research_specimen',10,0,1,2)
        before=len(self.store.get_events(self.world))
        outcome=self.g.m.advance(1)
        self.assertEqual(outcome['advanced_days'],0)
        self.assertEqual(len([e for e in self.store.get_events(self.world)
                              if e['event_type'].startswith('causal_')]),
                         len([e for e in self.store.get_events(self.world)[:before]
                              if e['event_type'].startswith('causal_')]))
        self.assertEqual(self.audit.run()['status'],'pass')

    def test_persistence_and_continuation_after_reopen(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'game.sqlite')
            st=WorldStore(path)
            try:
                world=create_scenario(st,'restart')
                g=CommandGateway(st,world)
                WorldIncidents(g).set_enabled(True)
                CausalHistory(g).set_enabled(True)
                g.m.advance(25)
                CausalHistory(g).choose('security_coverage_gap','ingen',1,
                                        'prioritize_review')
                saved=g.m.snapshot()
                chosen_before=next(a for a in CausalHistory(g).status()['arcs']
                    if (a['rule_id'],a['subject_id'],a['occurrence']) ==
                    ('security_coverage_gap','ingen',1))
                self.assertEqual(chosen_before['choice'],'prioritize_review')
                saved_choice_event_id=chosen_before['choice_event_id']
            finally:
                st.close()
            st=WorldStore(path)
            try:
                g=CommandGateway(st,world)
                self.assertEqual(g.m.snapshot(),saved)
                self.assertEqual(WorldAudit(g).run()['status'],'pass')
                # The selected branch must survive a *cold reopen* before
                # any more simulation. Never assume its position in the
                # newest-first listing; later maintenance arcs will appear.
                chosen_after_reopen=next(a for a in
                    CausalHistory(g).status()['arcs']
                    if (a['rule_id'],a['subject_id'],a['occurrence']) ==
                    ('security_coverage_gap','ingen',1))
                self.assertEqual(chosen_after_reopen['choice'],
                                 'prioritize_review')
                self.assertEqual(chosen_after_reopen['choice_event_id'],
                                 saved_choice_event_id)
                g.m.advance(15)
                self.assertEqual(g.context()['date'],'1985-02-10')
                self.assertEqual(WorldAudit(g).run()['status'],'pass')
                arcs=CausalHistory(g).status()['arcs']
                self.assertTrue(any(a['rule_id']=='maintenance_review_due'
                                    for a in arcs))
                chosen_after_advance=next(a for a in arcs
                    if (a['rule_id'],a['subject_id'],a['occurrence']) ==
                    ('security_coverage_gap','ingen',1))
                self.assertEqual(chosen_after_advance['choice'],
                                 'prioritize_review')
                self.assertEqual(chosen_after_advance['choice_event_id'],
                                 saved_choice_event_id)
            finally:
                st.close()

    def test_no_ai_calls_in_audit_report(self):
        self.engines()
        self.g.m.advance(1)
        r=self.audit.run()
        self.assertEqual(r['api_calls'],0)
        self.assertFalse(r['action_executed'])
        self.assertTrue(r['read_only'])

    def test_project_completion_still_releases_allocation(self):
        self.g.m.start_project('research_specimen',1,0,1,0)
        result=self.g.m.advance(1)
        self.assertEqual(result['stop_reason'],'project_completed')
        project=self.g.m.snapshot()[1]['research_specimen']['state']
        self.assertEqual(project['status'],'completed')
        self.assertEqual(project['assigned_staff'],0)
        self.assertEqual(self.audit.run()['status'],'pass')
