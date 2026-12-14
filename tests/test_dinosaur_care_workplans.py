import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_care_workplans import DinosaurCareWorkplans

class WorkplanTests(unittest.TestCase):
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
                VALUES(?,1,'a',?,?,?,'urgent_review','assigned','wu',?,NULL,'')""",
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
    def test_empty(self):
        self.assertEqual(self.obj.status()['plans'],[])
    def test_schedule(self):
        self.assertEqual(self.schedule()['status'],'scheduled')
    def test_active(self):
        self.schedule()
        self.assertEqual(self.obj.status()['active_count'],1)
    def test_idempotent(self):
        self.schedule()
        self.assertFalse(self.schedule()['action_executed'])
    def test_no_duplicate(self):
        self.schedule()
        self.schedule()
        self.assertEqual(len(self.obj.status()['plans']),1)
    def test_invalid_case_id(self):
        with self.assertRaises(ValueError):self.schedule(0)
    def test_missing_case(self):
        with self.assertRaises(ValueError):self.schedule(20)
    def test_invalid_person(self):
        with self.assertRaises(ValueError):self.schedule(pid='none')
    def test_invalid_date(self):
        with self.assertRaises(ValueError):self.schedule(due='invalid')
    def test_invalid_note(self):
        with self.assertRaises(ValueError):self.schedule(note='')
    def test_unassigned_case(self):
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='open' WHERE case_id=1")
        with self.assertRaises(ValueError):self.schedule()
    def test_resolved_case(self):
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='resolved' WHERE case_id=1")
        with self.assertRaises(ValueError):self.schedule()
    def test_hidden_dinosaur(self):
        self.change('a',discovered=False)
        with self.assertRaises(ValueError):self.schedule()
    def test_dead_dinosaur(self):
        self.change('a',alive=False)
        with self.assertRaises(ValueError):self.schedule()
    def test_wrong_site(self):
        self.change('a',site_id='sorna')
        with self.assertRaises(ValueError):self.schedule()
    def test_inactive_department(self):
        self.change('dept_care',status='inactive')
        with self.assertRaises(ValueError):self.schedule()
    def test_no_spending(self):
        before=self.g.context()['cash_cents']
        self.schedule()
        self.assertEqual(before,self.g.context()['cash_cents'])
    def test_read_only(self):
        self.schedule()
        before=self.m.conn.total_changes
        self.obj.status()
        self.assertEqual(before,self.m.conn.total_changes)
    def test_hidden_report(self):
        self.schedule()
        self.change('a',discovered=False)
        self.assertEqual(self.obj.status()['plans'],[])
    def test_closed(self):
        self.schedule()
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET status='resolved' WHERE case_id=1")
        self.assertEqual(self.obj.status()['plans'][0]['phase'],'closed')
    def test_changed_assignment(self):
        self.schedule()
        with self.m.transaction():
            self.m.conn.execute("UPDATE dinosaur_care_cases SET assignee_id='other' WHERE case_id=1")
        self.assertIn('assignment_changed',self.obj.status()['plans'][0]['blockers'])
    def test_priority(self):
        self.schedule()
        self.assertEqual(self.obj.status()['plans'][0]['attention'],'urgent_review')
    def test_no_auto_resolution(self):
        self.schedule()
        self.assertEqual(self.obj.status()['plans'][0]['case_status'],'assigned')
    def test_other_world(self):
        self.schedule()
        g2=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(DinosaurCareWorkplans(g2).status()['plans'],[])
