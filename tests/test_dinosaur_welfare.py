"""Phase 08-09: purely read-only feeding-record/health attention queue."""
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch, STAGES
from jp_core.embryo_batches import EmbryoBatches
from jp_core.embryo_inventory import EmbryoInventory
from jp_core.dinosaur_lifecycle import DinosaurLifecycle
from jp_core.dinosaur_care import DinosaurCare
from jp_core.dinosaur_welfare import DinosaurWelfare


class WelfareTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'welfare')
        self.g=CommandGateway(self.store,self.wid)
        self.welfare=DinosaurWelfare(self.g)

    def update(self,entity_id,**changes):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            obj=es[entity_id]
            obj['state'].update(changes)
            self.g.m.save(obj)

    def prepare(self):
        self.g.m.hire('wu',0,'welfare-hire')
        self.store.add_entity(self.wid,'nublar_lab','facility','Laboratory',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        self.update('nublar',land_rights='leased')
        for stage,tech in STAGES:
            self.update(tech,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Review '+stage)
        b=EmbryoBatches(self.g)
        b.create('batch','velociraptor','nublar','nublar_lab','wu',1,'Plan')
        b.decide('batch','approve')
        inv=EmbryoInventory(self.g)
        inv.register('egg','batch','wu','Register')
        inv.transition('egg','incubating','wu','Lab')
        inv.transition('egg','viability_review','wu','Lab')
        DinosaurLifecycle(self.g).hatch('egg','raptor1','wu','Hatch')

    def row(self,days=7):
        return self.welfare.review(feed_review_days=days)['animals'][0]

    def test_fresh_world_empty_and_readonly(self):
        changes=self.g.m.conn.total_changes
        report=self.welfare.review()
        self.assertEqual(report['animals'],[])
        self.assertEqual(report['urgent_count'],0)
        self.assertEqual(changes,self.g.m.conn.total_changes)

    def test_unfed_animal_flagged_but_not_diagnosed(self):
        self.prepare()
        r=self.row()
        self.assertIn('no_feeding_record',r['flags'])
        self.assertIn('health_unassessed',r['flags'])
        self.assertFalse(r['clinically_diagnosed'])

    def test_out_of_stock_flag(self):
        self.prepare()
        self.assertIn('feed_stock_empty',self.row()['flags'])

    def test_paid_stock_clears_empty_flag_not_feeding_flag(self):
        self.prepare()
        DinosaurCare(self.g).purchase('nublar','meat',10,100,'care-supply')
        r=self.row()
        self.assertNotIn('feed_stock_empty',r['flags'])
        self.assertIn('no_feeding_record',r['flags'])

    def test_recorded_feed_clears_missing(self):
        self.prepare()
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'care-supply')
        care.feed('raptor1','meat',2,'wu','Ration')
        self.assertNotIn('no_feeding_record',self.row()['flags'])

    def test_recorded_feed_becomes_overdue_on_day_eight(self):
        self.prepare()
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'care-supply')
        care.feed('raptor1','meat',2,'wu','Ration')
        self.g.m.advance(8)
        self.assertIn('feeding_record_overdue',self.row()['flags'])
        self.assertEqual(self.row()['days_since_feed'],8)

    def test_recorded_feed_not_overdue_on_day_seven(self):
        self.prepare()
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'care-supply')
        care.feed('raptor1','meat',2,'wu','Ration')
        self.g.m.advance(7)
        self.assertNotIn('feeding_record_overdue',self.row()['flags'])

    def test_health_critical_urgent(self):
        self.prepare()
        DinosaurLifecycle(self.g).health('raptor1','critical','wu','Vet report')
        report=self.welfare.review()
        self.assertIn('critical_health_record',report['animals'][0]['flags'])
        self.assertEqual(report['urgent_count'],1)

    def test_health_needs_care_review(self):
        self.prepare()
        DinosaurLifecycle(self.g).health('raptor1','needs_care','wu','Vet report')
        self.assertIn('needs_care_record',self.row()['flags'])

    def test_inactive_lab_urgent(self):
        self.prepare()
        self.update('nublar_lab',status='building')
        self.assertIn('housing_facility_unavailable',self.row()['flags'])
        self.assertEqual(self.welfare.review()['urgent_count'],1)

    def test_deceased_not_in_living_welfare_queue(self):
        self.prepare()
        DinosaurLifecycle(self.g).health('raptor1','deceased','wu','Loss')
        self.assertEqual(self.welfare.review()['living_count_reviewed'],0)

    def test_no_flags_not_claimed_welfare_safe(self):
        self.prepare()
        DinosaurLifecycle(self.g).health('raptor1','stable','wu','Vet')
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'care-supply')
        care.feed('raptor1','meat',2,'wu','Ration')
        r=self.row()
        self.assertEqual(r['flags'],[])
        self.assertEqual(r['attention'],'observed_no_flag')
        self.assertFalse(r['biological_needs_verified'])
        self.assertFalse(self.welfare.review()['auto_starvation'])

    def test_invalid_days_rejected(self):
        for x in (0,-1,366,True,None,'7'):
            with self.assertRaises(ValueError):
                self.welfare.review(feed_review_days=x)

    def test_invalid_site_rejected(self):
        for x in ('research_base','',True,None):
            with self.assertRaises(ValueError):
                self.welfare.review(site_id=x) if x is not None else self.welfare.review(site_id='unknown')

    def test_site_filter_sorna_no_nublar_animals(self):
        self.prepare()
        self.assertEqual(self.welfare.review('sorna')['animals'],[])
        self.assertEqual(self.welfare.review('nublar')['living_count_reviewed'],1)

    def test_welfare_never_changes_cash_or_health(self):
        self.prepare()
        before=self.g.m.snapshot()
        changes=self.g.m.conn.total_changes
        self.welfare.review()
        self.welfare.review('nublar',3)
        self.assertEqual(before,self.g.m.snapshot())
        self.assertEqual(changes,self.g.m.conn.total_changes)

    def test_world_lines_separate(self):
        other=create_scenario(self.store,'alternate')
        self.prepare()
        self.assertEqual(DinosaurWelfare(CommandGateway(self.store,other))
                         .review()['living_count_reviewed'],0)

    def test_configured_shorter_interval_is_only_an_alert(self):
        self.prepare()
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'care-supply')
        care.feed('raptor1','meat',2,'wu','Ration')
        self.g.m.advance(3)
        self.assertIn('feeding_record_overdue',self.row(2)['flags'])
        self.assertNotIn('feeding_record_overdue',self.row(7)['flags'])
        self.assertEqual(self.g.m.snapshot()[1]['raptor1']['state']['health'],'unknown')
