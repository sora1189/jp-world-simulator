"""08-10: explicit logged care alerts, acknowledgments, guarded resolution."""
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch, STAGES
from jp_core.embryo_batches import EmbryoBatches
from jp_core.embryo_inventory import EmbryoInventory
from jp_core.dinosaur_lifecycle import DinosaurLifecycle
from jp_core.dinosaur_care import DinosaurCare
from jp_core.welfare_cases import WelfareCases


class WelfareCaseTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'carecases')
        self.g=CommandGateway(self.st,self.wid)
        self.c=WelfareCases(self.g)

    def change(self,id,**state):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            entity=es[id]
            entity['state'].update(state)
            self.g.m.save(entity)

    def prepare(self):
        self.g.m.hire('wu',0,'wu-case')
        self.st.add_entity(self.wid,'nublar_lab','facility','Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        self.change('nublar',land_rights='leased')
        for stage,tid in STAGES:
            self.change(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Study '+stage)
        b=EmbryoBatches(self.g)
        b.create('b','velociraptor','nublar','nublar_lab','wu',1,'Plan')
        b.decide('b','approve')
        i=EmbryoInventory(self.g)
        i.register('e','b','wu','Lab')
        i.transition('e','incubating','wu','Lab')
        i.transition('e','viability_review','wu','Lab')
        DinosaurLifecycle(self.g).hatch('e','d','wu','Observed')

    def find(self,flag):
        return next(x for x in self.c.status()['cases'] if x['flag']==flag)

    def test_empty_readonly_no_table(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(self.c.status()['cases'],[])
        self.assertEqual(before,self.g.m.conn.total_changes)
        self.assertFalse(self.c._exists())

    def test_no_animal_no_case(self):
        result=self.c.capture()
        self.assertEqual(result['created'],0)
        self.assertFalse(self.c._exists())

    def test_create_from_real_flags(self):
        self.prepare()
        result=self.c.capture()
        self.assertEqual(result['created'],3)
        self.assertEqual(self.c.status()['open_count'],3)
        self.assertIn('no_feeding_record',[x['flag'] for x in self.c.status()['cases']])

    def test_duplicate_capture_no_new_events(self):
        self.prepare()
        self.c.capture()
        before=len(self.st.get_events(self.wid))
        self.assertEqual(self.c.capture()['status'],'unchanged')
        self.assertEqual(before,len(self.st.get_events(self.wid)))

    def test_acknowledge_records_named_employee(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        result=self.c.decide(id,'acknowledge','wu','Purchasing requested')
        self.assertEqual(result['status'],'acknowledged')
        self.assertEqual(self.c.status()['acknowledged_count'],1)
        self.assertEqual(self.find('feed_stock_empty')['assigned_to'],'wu')

    def test_acknowledge_is_idempotent(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        self.c.decide(id,'acknowledge','wu','Requested')
        self.assertEqual(self.c.decide(id,'acknowledge','wu','Requested')
                         ['status'],'unchanged')

    def test_cannot_resolve_active_flag(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        with self.assertRaises(ValueError):
            self.c.decide(id,'resolve','wu','All fixed')
        self.assertEqual(self.find('feed_stock_empty')['status'],'open')

    def test_resolve_after_feed_purchase(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        DinosaurCare(self.g).purchase('nublar','meat',10,100,'food')
        self.assertEqual(self.c.decide(id,'resolve','wu','Purchased')
                         ['status'],'resolved')
        self.assertEqual(self.c.status()['resolved_count'],1)

    def test_resolved_case_not_reopened_without_flag(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        DinosaurCare(self.g).purchase('nublar','meat',10,100,'food')
        self.c.decide(id,'resolve','wu','Purchased')
        old=len(self.c.status()['cases'])
        self.c.capture()
        self.assertEqual(len(self.c.status()['cases']),old)

    def test_recurrence_can_create_new_case(self):
        self.prepare()
        self.c.capture()
        id=self.find('feed_stock_empty')['case_id']
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',1,100,'food')
        self.c.decide(id,'resolve','wu','Purchased')
        care.feed('d','meat',1,'wu','Fed')
        self.c.capture()
        cases=[x for x in self.c.status()['cases']
               if x['flag']=='feed_stock_empty']
        self.assertEqual(len(cases),2)
        self.assertEqual(cases[-1]['status'],'open')

    def test_no_care_executed_by_acknowledgment(self):
        self.prepare()
        self.c.capture()
        before=self.g.m.snapshot()
        id=self.find('health_unassessed')['case_id']
        self.c.decide(id,'acknowledge','wu','Check tomorrow')
        self.assertEqual(before,self.g.m.snapshot())

    def test_nonemployee_cannot_decide(self):
        self.prepare()
        self.c.capture()
        id=self.find('health_unassessed')['case_id']
        with self.assertRaises(ValueError):
            self.c.decide(id,'acknowledge','player','Note')

    def test_bad_case_id_or_note_rejected(self):
        self.prepare()
        self.c.capture()
        for bad in (0,-1,True,None,'1'):
            with self.assertRaises(ValueError):
                self.c.decide(bad,'acknowledge','wu','Note')
        with self.assertRaises(ValueError):
            self.c.decide(1,'acknowledge','wu','  ')

    def test_case_world_isolation(self):
        self.prepare()
        self.c.capture()
        other=create_scenario(self.st,'other')
        report=WelfareCases(CommandGateway(self.st,other)).status()
        self.assertEqual(report['cases'],[])

    def test_readonly_after_cases_exist(self):
        self.prepare()
        self.c.capture()
        before=self.g.m.conn.total_changes
        self.c.status()
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_save_reopen_cases(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'db.sqlite')
            st=WorldStore(path)
            try:
                wid=create_scenario(st,'save')
                g=CommandGateway(st,wid)
                self.assertEqual(WelfareCases(g).status()['cases'],[])
                st.add_entity(wid,'d1','dinosaur','Dino',
                    definition={'species_id':'velociraptor'},
                    state={'alive':True,'health':'unknown',
                           'site_id':'nublar','location_id':'lab_initial',
                           'housing':'lab_quarantine'})
                self.assertGreater(WelfareCases(g).capture()['created'],0)
            finally:
                st.close()
            st=WorldStore(path)
            try:
                self.assertGreater(len(WelfareCases(
                    CommandGateway(st,wid)).status()['cases']),0)
            finally:
                st.close()

    def test_no_automatic_actions_after_days(self):
        self.prepare()
        self.c.capture()
        count=len(self.c.status()['cases'])
        self.g.m.advance(3)
        self.assertEqual(len(self.c.status()['cases']),count)
