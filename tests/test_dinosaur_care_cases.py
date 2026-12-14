import json
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.dinosaur_care_cases import DinosaurCareCases,daily_cases

class CareCasesTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'carecases')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.m.hire('wu',0,'hire-wu')
        self.animal('a')
        self.obj=DinosaurCareCases(self.g)

    def animal(self,aid,**kw):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,site_id='nublar',housing='paddock')
        s.update(kw)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',
            definition={'species_id':'velociraptor'},state=s)

    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)

    def observation(self,attention='review',aid='a',day=None):
        day=day or self.day
        with self.m.transaction():
            self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_observations(
                world_id TEXT NOT NULL, game_date TEXT NOT NULL,
                dinosaur_id TEXT NOT NULL,person_id TEXT NOT NULL,
                details_json TEXT NOT NULL, PRIMARY KEY(world_id,game_date,dinosaur_id))""")
            self.m.conn.execute("INSERT OR REPLACE INTO dinosaur_observations VALUES(?,?,?,?,?)",
                (self.wid,day,aid,'wu',json.dumps({'attention':attention,'flags':[]})))

    def tick(self,day=None):
        with self.m.transaction():
            return daily_cases(self.m,day or self.day)

    def case(self):
        return self.obj.status()['cases'][0]

    def open(self):
        self.observation()
        self.tick()

    def test_no_observation_no_case(self):
        self.assertEqual(self.tick()['created'],0)
    def test_routine_no_case(self):
        self.observation('routine')
        self.assertEqual(self.tick()['created'],0)
    def test_attention_opens_case(self):
        self.open()
        self.assertEqual(self.case()['status'],'open')
    def test_urgent_opens_case(self):
        self.observation('urgent_review')
        self.tick()
        self.assertEqual(self.case()['attention'],'urgent_review')
    def test_no_duplicate(self):
        self.open()
        self.assertEqual(self.tick()['created'],0)
        self.assertEqual(self.obj.status()['active_count'],1)
    def test_undiscovered_no_case(self):
        self.animal('secret',discovered=False,origin='natural')
        self.observation(aid='secret')
        self.assertEqual(self.tick()['created'],0)
    def test_deceased_no_case(self):
        self.change('a',alive=False)
        self.observation()
        self.assertEqual(self.tick()['created'],0)
    def test_no_fabricated_money(self):
        cash=self.g.context()['cash_cents']
        self.open()
        self.assertEqual(cash,self.g.context()['cash_cents'])
    def test_readonly(self):
        self.open()
        n=self.m.conn.total_changes
        self.obj.status()
        self.assertEqual(n,self.m.conn.total_changes)
    def test_assign_needs_active_department(self):
        self.open()
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'assign','wu','review')
    def test_assign_valid(self):
        self.open()
        self.change('dept_care',status='active')
        self.assertEqual(self.obj.decide(self.case()['case_id'],'assign','wu','review')['status'],'assigned')
    def test_assign_idempotent(self):
        self.open()
        self.change('dept_care',status='active')
        cid=self.case()['case_id']
        self.obj.decide(cid,'assign','wu','review')
        self.assertFalse(self.obj.decide(cid,'assign','wu','review')['action_executed'])
    def test_assign_rejects_player(self):
        self.open()
        self.change('dept_care',status='active')
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'assign','player','review')
    def test_resolve_requires_new_observation(self):
        self.open()
        self.change('dept_care',status='active')
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'resolve','wu','review')
    def test_resolve_rejects_persistent_issue(self):
        self.open()
        self.change('dept_care',status='active')
        self.observation('review',day='1985-01-02')
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'resolve','wu','review')
    def test_bad_case_id(self):
        self.open()
        self.change('dept_care',status='active')
        with self.assertRaises(ValueError):
            self.obj.decide(0,'assign','wu','review')
    def test_bad_note(self):
        self.open()
        self.change('dept_care',status='active')
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'assign','wu',' ')
    def test_bad_action(self):
        self.open()
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'discard','wu','review')
    def test_hidden_after_open_not_visible(self):
        self.open()
        self.change('a',discovered=False)
        self.assertEqual(self.obj.status()['cases'],[])
    def test_cross_world(self):
        self.open()
        other=CommandGateway(self.st,create_scenario(self.st,'elsewhere'))
        self.assertEqual(DinosaurCareCases(other).status()['cases'],[])
    def test_no_treatment(self):
        self.open()
        self.assertEqual(self.case()['status'],'open')
        self.assertFalse(any(e['event_type']=='dinosaur_treatment_simulated'
            for e in self.st.get_events(self.wid)))
    def test_event_created(self):
        self.open()
        self.assertTrue(any(e['event_type']=='dinosaur_care_case_opened'
            for e in self.st.get_events(self.wid)))
    def test_no_duplicate_open_event(self):
        self.open()
        n=len(self.st.get_events(self.wid))
        self.tick()
        self.assertEqual(n,len(self.st.get_events(self.wid)))
    def test_cannot_resolve_without_employee(self):
        self.open()
        self.change('dept_care',status='active')
        with self.assertRaises(ValueError):
            self.obj.decide(self.case()['case_id'],'resolve','invalid','review')
