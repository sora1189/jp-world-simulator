"""Phase 08-11: assignment and deadlines are administrative, not auto-care."""
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.welfare_cases import WelfareCases
from jp_core.welfare_followup import WelfareFollowup
from jp_core.dinosaur_care import DinosaurCare


class WelfareFollowupTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'followup')
        self.g=CommandGateway(self.store,self.world)
        self.f=WelfareFollowup(self.g)

    def change(self,eid,**state):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            entity=entities[eid]
            entity['state'].update(state)
            self.g.m.save(entity)

    def prepare(self):
        self.g.m.hire('wu',0,'followup-employee')
        self.store.add_entity(self.world,'dino','dinosaur','Dino',
            definition={'species_id':'velociraptor'},
            state={'alive':True,'health':'unknown','site_id':'nublar',
                   'location_id':'lab_initial','housing':'lab_quarantine'})
        WelfareCases(self.g).capture()
        self.case=next(x['case_id'] for x in WelfareCases(self.g).status()['cases']
                       if x['flag']=='feed_stock_empty')

    def plan(self,due='1985-01-03',note='Arrange feed purchase'):
        return self.f.schedule(self.case,'wu',due,note)

    def row(self):
        return next(x for x in self.f.report()['cases']
                    if x['case_id']==self.case)

    def test_initial_readonly_no_table(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(self.f.report()['cases'],[])
        self.assertFalse(self.f._exists())
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_unassigned_case_marked(self):
        self.prepare()
        self.assertEqual(self.row()['attention'],'assignment_required')

    def test_scheduling_records_due_and_employee(self):
        self.prepare()
        self.assertEqual(self.plan()['status'],'scheduled')
        self.assertEqual(self.row()['due_date'],'1985-01-03')
        self.assertTrue(self.row()['assignee_available'])
        self.assertFalse(self.row()['care_executed'])

    def test_case_becomes_due_soon(self):
        self.prepare()
        self.plan()
        self.assertEqual(self.row()['attention'],'due_soon')

    def test_future_schedule_has_no_warning(self):
        self.prepare()
        self.plan('1985-01-15')
        self.assertEqual(self.row()['attention'],'scheduled')

    def test_time_progress_makes_case_overdue_without_auto_actions(self):
        self.prepare()
        self.plan('1985-01-03')
        before=DinosaurCare(self.g)._stocks()
        self.g.m.advance(4)
        self.assertEqual(self.row()['attention'],'overdue')
        self.assertEqual(DinosaurCare(self.g)._stocks(),before)

    def test_deadline_today_not_overdue(self):
        self.prepare()
        self.plan('1985-01-01')
        self.assertEqual(self.row()['attention'],'due_soon')
        self.assertEqual(self.row()['days_to_due'],0)

    def test_duplicate_plan_has_no_new_event(self):
        self.prepare()
        self.plan()
        count=len(self.store.get_events(self.world))
        self.assertEqual(self.plan()['status'],'unchanged')
        self.assertEqual(count,len(self.store.get_events(self.world)))

    def test_reschedule_records_previous_due_date(self):
        self.prepare()
        self.plan()
        self.plan('1985-01-08')
        event=[e for e in self.store.get_events(self.world)
               if e['event_type']=='welfare_followup_scheduled'][-1]
        self.assertEqual(event['payload']['previous_due_date'],'1985-01-03')

    def test_expired_assignee_flagged(self):
        self.prepare()
        self.plan('1985-01-10')
        self.change('wu',alive=False)
        self.assertEqual(self.row()['attention'],'assignment_required')

    def test_reassign_requires_active_person(self):
        self.prepare()
        for person in ('player','nobody',''):
            with self.assertRaises(ValueError):
                self.f.schedule(self.case,person,'1985-01-03','Note')

    def test_invalid_date_rejected(self):
        self.prepare()
        for due in ('1985-02-30','1984-12-31','1985/01/03','',None):
            with self.assertRaises(ValueError):
                self.f.schedule(self.case,'wu',due,'Note')
        self.assertFalse(self.f._exists())

    def test_bad_case_id_and_note_rejected(self):
        self.prepare()
        for case_id in (0,-1,True,'1',999999):
            with self.assertRaises(ValueError):
                self.f.schedule(case_id,'wu','1985-01-05','Note')
        with self.assertRaises(ValueError):
            self.f.schedule(self.case,'wu','1985-01-05','  ')

    def test_resolved_case_cannot_be_rescheduled(self):
        self.prepare()
        self.change('nublar',land_rights='leased')
        DinosaurCare(self.g).purchase('nublar','meat',1,100,'food')
        WelfareCases(self.g).decide(self.case,'resolve','wu','Stock purchased')
        with self.assertRaises(ValueError):
            self.plan()
        self.assertEqual(self.row()['attention'],'resolved')

    def test_readonly_after_plan(self):
        self.prepare()
        self.plan()
        before=self.g.m.conn.total_changes
        self.f.report()
        self.f.report(0)
        self.assertEqual(self.g.m.conn.total_changes,before)

    def test_invalid_window_rejected(self):
        for x in (-1,366,True,None,'2'):
            with self.assertRaises(ValueError):
                self.f.report(x)

    def test_other_world_isolated(self):
        self.prepare()
        self.plan()
        other=create_scenario(self.store,'other')
        self.assertEqual(WelfareFollowup(CommandGateway(self.store,other))
                         .report()['cases'],[])

    def test_executive_authorization(self):
        self.prepare()
        self.change('player',alive=False)
        with self.assertRaises(ValueError):
            self.plan()
        self.assertFalse(self.f._exists())

    def test_db_reopen_persists_plan(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'db.sqlite')
            st=WorldStore(path)
            try:
                wid=create_scenario(st,'persist')
                g=CommandGateway(st,wid)
                g.m.hire('wu',0,'employee')
                st.add_entity(wid,'dino','dinosaur','Dino',
                    definition={'species_id':'velociraptor'},
                    state={'alive':True,'health':'unknown','site_id':'nublar',
                           'location_id':'lab_initial','housing':'lab_quarantine'})
                WelfareCases(g).capture()
                case=WelfareCases(g).status()['cases'][0]['case_id']
                WelfareFollowup(g).schedule(case,'wu','1985-01-10','Inspect')
            finally:
                st.close()
            st=WorldStore(path)
            try:
                result=WelfareFollowup(CommandGateway(st,wid)).report()
                self.assertEqual(next(x for x in result['cases']
                    if x['case_id']==case)['due_date'],'1985-01-10')
            finally:
                st.close()
