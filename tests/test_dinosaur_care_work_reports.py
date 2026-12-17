import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_care_workplans import DinosaurCareWorkplans
from jp_core.dinosaur_care_work_reports import DinosaurCareWorkReports

class WorkReportTests(unittest.TestCase):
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
    def test_initial_empty(self):
        self.assertEqual(DinosaurCareWorkReports(self.g).status()['count'],0)
    def test_attest(self):
        x=self.ready()
        self.assertEqual(x.attest(1,'wu','状況の確認を実施')['status'],'reported')
    def test_idempotent(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        self.assertFalse(x.attest(1,'wu','確認')['action_executed'])
    def test_report_readonly(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        n=self.m.conn.total_changes
        x.status()
        self.assertEqual(n,self.m.conn.total_changes)
    def test_no_auto_case_resolution(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        self.assertEqual(x.status()['reports'][0]['case_status'],'assigned')
    def test_no_auto_care(self):
        x=self.ready()
        self.assertFalse(x.attest(1,'wu','確認')['treatment_performed'])
    def test_wrong_person(self):
        x=self.ready()
        with self.assertRaises(ValueError): x.attest(1,'other','確認')
    def test_bad_case_id(self):
        x=self.ready()
        with self.assertRaises(ValueError): x.attest(0,'wu','確認')
    def test_missing_case(self):
        x=self.ready()
        with self.assertRaises(ValueError): x.attest(99,'wu','確認')
    def test_empty_note(self):
        x=self.ready()
        with self.assertRaises(ValueError): x.attest(1,'wu','')
    def test_unassigned(self):
        x=self.ready()
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='open' WHERE case_id=1")
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_resolved(self):
        x=self.ready()
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='resolved' WHERE case_id=1")
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_dead_animal(self):
        x=self.ready()
        self.change('a',alive=False)
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_hidden_animal(self):
        x=self.ready()
        self.change('a',discovered=False)
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_hidden_report(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        self.change('a',discovered=False)
        self.assertEqual(x.status()['reports'],[])
    def test_wrong_site(self):
        x=self.ready()
        self.change('a',site_id='sorna')
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_department_inactive(self):
        x=self.ready()
        self.change('dept_care',status='inactive')
        with self.assertRaises(ValueError): x.attest(1,'wu','確認')
    def test_no_spend(self):
        x=self.ready()
        cash=self.g.context()['cash_cents']
        x.attest(1,'wu','確認')
        self.assertEqual(self.g.context()['cash_cents'],cash)
    def test_event_audit(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        rows=[e for e in self.st.get_events(self.wid)
              if e['event_type']=='dinosaur_care_work_reported']
        self.assertEqual(len(rows),1)
        self.assertFalse(rows[0]['payload']['care_treatment_executed'])
    def test_other_world(self):
        x=self.ready()
        x.attest(1,'wu','確認')
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(DinosaurCareWorkReports(other).status()['count'],0)
