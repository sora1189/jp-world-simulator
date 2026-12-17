import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_care_workplans import DinosaurCareWorkplans
from jp_core.dinosaur_care_work_reports import DinosaurCareWorkReports
from jp_core.dinosaur_care_audit import audit
from datetime import date,timedelta

class CareAuditTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'workplans')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.m.hire('wu',0,'hire-wu')
        s=initial_state(self.day)
        s.update(founder('a'))
        s.update(alive=True,site_id='nublar',housing='paddock')
        self.st.add_entity(self.wid,'a','dinosaur','Dino',
            definition={'species_id':'velociraptor'},state=s)
        self.change('ingen',active=True)
        self.change('dept_care',status='active',head_id='wu')
        with self.m.transaction():
            self.m.conn.execute("""CREATE TABLE dinosaur_care_cases(
                world_id TEXT,case_id INTEGER PRIMARY KEY AUTOINCREMENT,
                dinosaur_id TEXT,opened_date TEXT,source_observation_date TEXT,
                attention TEXT,status TEXT,assignee_id TEXT,updated_date TEXT,
                resolved_date TEXT,resolution_note TEXT)""")
            self.m.conn.execute("""INSERT INTO dinosaur_care_cases
                VALUES(?,1,'a',? ,?,'urgent_review','assigned','wu',?,NULL,'')""",
                (self.wid,self.day,self.day,self.day))
            self.m.conn.execute("""CREATE TABLE internal_staff_members(
                world_id TEXT,person_id TEXT,scope TEXT,skill TEXT)""")
            self.m.conn.execute("""INSERT INTO internal_staff_members
                VALUES(?,'wu','dept_care','operations')""",(self.wid,))
            self.m.conn.execute("""CREATE TABLE care_staff_sites(
                world_id TEXT,person_id TEXT,site_id TEXT)""")
            self.m.conn.execute("""INSERT INTO care_staff_sites
                VALUES(?,'wu','nublar')""",(self.wid,))
        self.obj=DinosaurCareWorkplans(self.g)
    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)
    def schedule(self,cid=1,pid='wu',due=None,note='状況確認'):
        return self.obj.schedule(cid,pid,due or self.day,note)
    def ready(self):
        self.obj.schedule(1,'wu',self.day,'確認')
        return DinosaurCareWorkReports(self.g)
    def later(self,days):
        later=(date.fromisoformat(self.day)+timedelta(days=days)).isoformat()
        with self.m.transaction():
            self.m.conn.execute("UPDATE worlds SET current_date=? WHERE world_id=?",
                                (later,self.wid))
    def case(self):
        return audit(self.g)['cases'][0]
    def test_unassigned_no_plan(self):
        self.assertIn('workplan_missing',self.case()['issues'])
    def test_unassigned_flag(self):
        self.assertEqual(self.case()['case_status'],'assigned')
    def test_missing_report(self):
        self.assertIn('work_report_missing',self.case()['issues'])
    def test_plan_today(self):
        self.schedule()
        self.assertFalse(self.case()['overdue'])
    def test_overdue(self):
        self.schedule()
        self.later(2)
        self.assertTrue(self.case()['overdue'])
    def test_urgent_overdue_priority(self):
        self.schedule()
        self.later(2)
        self.assertEqual(self.case()['priority'],'critical')
    def test_overdue_aggregate(self):
        self.schedule()
        self.later(2)
        self.assertEqual(audit(self.g)['overdue_count'],1)
    def test_stale_case(self):
        self.later(8)
        self.assertIn('stalled_case',self.case()['issues'])
    def test_stale_threshold_zero(self):
        self.assertEqual(audit(self.g,0)['stalled_count'],1)
    def test_invalid_stale_threshold(self):
        with self.assertRaises(ValueError):audit(self.g,-1)
    def test_invalid_bool_threshold(self):
        with self.assertRaises(ValueError):audit(self.g,True)
    def test_no_future_records(self):
        self.schedule()
        self.assertEqual(audit(self.g)['cases'][0]['age_days'],0)
    def test_completed_case_not_overdue(self):
        self.schedule()
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='resolved' WHERE case_id=1")
        self.later(2)
        self.assertFalse(self.case()['overdue'])
        self.assertEqual(self.case()['priority'],'closed')
    def test_hidden_dinosaur(self):
        self.change('a',discovered=False)
        self.assertEqual(audit(self.g)['cases'],[])
    def test_no_mutation(self):
        before=self.m.conn.total_changes
        audit(self.g)
        self.assertEqual(before,self.m.conn.total_changes)
    def test_world_isolation(self):
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(audit(other)['cases'],[])
    def test_report_completed_followup(self):
        self.ready().attest(1,'wu','確認')
        self.assertIn('followup_observation_missing',self.case()['issues'])
    def test_closed_no_issues(self):
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='resolved' WHERE case_id=1")
        self.assertEqual(self.case()['issues'],[])
    def test_open_case_flag(self):
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='open',assignee_id=NULL WHERE case_id=1")
        self.assertIn('unassigned_case',self.case()['issues'])
    def test_read_only_indicator(self):
        self.assertTrue(audit(self.g)['read_only'])
