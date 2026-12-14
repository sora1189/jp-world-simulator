import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_care_workplans import DinosaurCareWorkplans
from jp_core.dinosaur_care_work_reports import DinosaurCareWorkReports
from jp_core.dinosaur_care_followup import DinosaurCareFollowup
from datetime import date,timedelta
import json

class CareFollowupTests(unittest.TestCase):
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
    def evidence(self):
        self.ready().attest(1,'wu','確認済み')
        return DinosaurCareFollowup(self.g)
    def new_observation(self,attention='routine'):
        later=(date.fromisoformat(self.day)+timedelta(days=1)).isoformat()
        with self.m.transaction():
            self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_observations(
              world_id TEXT,game_date TEXT,dinosaur_id TEXT,person_id TEXT,
              details_json TEXT, PRIMARY KEY(world_id,game_date,dinosaur_id))""")
            self.m.conn.execute("INSERT INTO dinosaur_observations VALUES(?,?,?,?,?)",
                (self.wid,later,'a','wu',json.dumps({'attention':attention})))
            self.m.conn.execute("UPDATE worlds SET current_date=? WHERE world_id=?",
                (later,self.wid))
        return later
    def test_initial_empty(self):
        self.assertEqual(DinosaurCareFollowup(self.g).status()['cases'][0]['phase'],
                         'awaiting_work_report')
    def test_no_work_report(self):
        obj=DinosaurCareFollowup(self.g)
        self.assertIn('work_report_missing',obj.status()['cases'][0]['blockers'])
    def test_work_report_then_waiting(self):
        obj=self.evidence()
        self.assertEqual(obj.status()['cases'][0]['phase'],'awaiting_followup_observation')
    def test_report_is_not_resolution(self):
        obj=self.evidence()
        self.assertEqual(obj.status()['unresolved_count'],1)
    def test_normal_followup_ready(self):
        obj=self.evidence()
        self.new_observation()
        self.assertEqual(obj.status()['ready_count'],1)
    def test_abnormal_followup_blocked(self):
        obj=self.evidence()
        self.new_observation('review')
        self.assertIn('abnormal_observation_persists',obj.status()['cases'][0]['blockers'])
    def test_verified_resolution(self):
        obj=self.evidence()
        self.new_observation()
        result=obj.verified_resolve(1,'wu','改善を再確認')
        self.assertEqual(result['status'],'resolved')
    def test_resolution_is_explicit(self):
        obj=self.evidence()
        self.new_observation()
        self.assertEqual(obj.status()['cases'][0]['case_status'],'assigned')
    def test_no_resolution_without_observation(self):
        obj=self.evidence()
        with self.assertRaises(ValueError): obj.verified_resolve(1,'wu','確認')
    def test_no_resolution_abnormal(self):
        obj=self.evidence()
        self.new_observation('urgent_review')
        with self.assertRaises(ValueError): obj.verified_resolve(1,'wu','確認')
    def test_resolution_idempotent(self):
        obj=self.evidence()
        self.new_observation()
        obj.verified_resolve(1,'wu','確認')
        self.assertFalse(obj.verified_resolve(1,'wu','確認')['action_executed'])
    def test_closed_phase(self):
        obj=self.evidence()
        self.new_observation()
        obj.verified_resolve(1,'wu','確認')
        self.assertEqual(obj.status()['cases'][0]['phase'],'closed')
    def test_wrong_employee(self):
        obj=self.evidence()
        self.new_observation()
        with self.assertRaises(ValueError): obj.verified_resolve(1,'player','確認')
    def test_invalid_case(self):
        obj=self.evidence()
        with self.assertRaises(ValueError): obj.verified_resolve(0,'wu','確認')
    def test_missing_case(self):
        obj=self.evidence()
        with self.assertRaises(ValueError): obj.verified_resolve(4,'wu','確認')
    def test_invalid_note(self):
        obj=self.evidence()
        with self.assertRaises(ValueError): obj.verified_resolve(1,'wu','')
    def test_inactive_department(self):
        obj=self.evidence()
        self.new_observation()
        self.change('dept_care',status='inactive')
        with self.assertRaises(ValueError): obj.verified_resolve(1,'wu','確認')
    def test_hidden_report(self):
        obj=self.evidence()
        self.change('a',discovered=False)
        self.assertEqual(obj.status()['cases'],[])
    def test_hidden_cannot_resolve(self):
        obj=self.evidence()
        self.new_observation()
        self.change('a',discovered=False)
        with self.assertRaises(ValueError): obj.verified_resolve(1,'wu','確認')
    def test_read_only(self):
        obj=self.evidence()
        before=self.m.conn.total_changes
        obj.status()
        self.assertEqual(before,self.m.conn.total_changes)
    def test_no_spending(self):
        obj=self.evidence()
        self.new_observation()
        cash=self.g.context()['cash_cents']
        obj.verified_resolve(1,'wu','確認')
        self.assertEqual(cash,self.g.context()['cash_cents'])
    def test_audit_event(self):
        obj=self.evidence()
        self.new_observation()
        obj.verified_resolve(1,'wu','確認')
        records=[e for e in self.st.get_events(self.wid)
                if e['event_type']=='dinosaur_care_case_verified_resolved']
        self.assertEqual(len(records),1)
        self.assertFalse(records[0]['payload']['treatment_performed'])
    def test_world_isolation(self):
        obj=self.evidence()
        self.new_observation()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(DinosaurCareFollowup(other).status()['cases'],[])
