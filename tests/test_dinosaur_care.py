"""Phase 08-08 paid feed stock, care audit and safe quarantine movement."""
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


class DinosaurCareTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'feeding')
        self.g=CommandGateway(self.store,self.wid)
        self.care=DinosaurCare(self.g)

    def state(self,entity_id,**updates):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[entity_id]
            e['state'].update(updates)
            self.g.m.save(e)

    def prepare(self):
        self.g.m.hire('wu',0,'care-hire')
        self.store.add_entity(self.wid,'nublar_lab','facility','Nublar Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        self.state('nublar',land_rights='leased')
        for stage,tid in STAGES:
            self.state(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Review '+stage)
        batch=EmbryoBatches(self.g)
        batch.create('batch','velociraptor','nublar','nublar_lab','wu',2,'Plan')
        batch.decide('batch','approve')
        inv=EmbryoInventory(self.g)
        inv.register('e1','batch','wu','Registered')
        inv.transition('e1','incubating','wu','Evidence')
        inv.transition('e1','viability_review','wu','Evidence')
        DinosaurLifecycle(self.g).hatch('e1','dino1','wu','Observed')

    def buy(self,quantity=10,price=100,reference='food-001',site='nublar',
            feed_type='meat'):
        return self.care.purchase(site,feed_type,quantity,price,reference)

    def feed(self,units=3,feed_type='meat'):
        return self.care.feed('dino1',feed_type,units,'wu','Delivered ration')

    def test_initial_read_only(self):
        count=self.g.m.conn.total_changes
        self.assertEqual(self.care.status()['animals'],[])
        self.assertEqual(self.care.status()['stock'],[])
        self.assertEqual(self.g.m.conn.total_changes,count)

    def test_no_animal_no_feed(self):
        self.state('nublar',land_rights='leased')
        self.buy()
        with self.assertRaises(ValueError):
            self.feed()

    def test_purchase_requires_land_rights(self):
        with self.assertRaises(ValueError):
            self.buy()
        self.assertEqual(self.care.status()['stock'],[])

    def test_purchase_spends_cash_exactly(self):
        self.state('nublar',land_rights='leased')
        cash=self.g.context()['cash_cents']
        result=self.buy(8,250)
        self.assertEqual(result['spent_cents'],2000)
        self.assertEqual(self.g.context()['cash_cents'],cash-2000)
        self.assertEqual(self.care.status('nublar')['stock'][0]['quantity'],8)

    def test_duplicate_cash_reference_rejected_atomically(self):
        self.state('nublar',land_rights='leased')
        self.buy(5,100,'duplicate')
        before=self.care.status()['stock']
        with self.assertRaises(ValueError):
            self.buy(7,100,'duplicate')
        self.assertEqual(self.care.status()['stock'],before)

    def test_purchases_accumulate(self):
        self.state('nublar',land_rights='leased')
        self.buy(4,100,'first')
        self.buy(7,100,'second')
        self.assertEqual(self.care.status('nublar')['stock'][0]['quantity'],11)

    def test_insufficient_funds_no_stock(self):
        self.state('nublar',land_rights='leased')
        with self.assertRaises(ValueError):
            self.buy(100000,1000000)
        self.assertEqual(self.care.status()['stock'],[])

    def test_feed_reduces_stock_and_preserves_health(self):
        self.prepare()
        self.buy()
        before=self.g.m.snapshot()[1]['dino1']['state'].copy()
        outcome=self.feed()
        self.assertEqual(outcome['units_consumed'],3)
        self.assertEqual(self.care.status('nublar')['stock'][0]['quantity'],7)
        self.assertEqual(self.g.m.snapshot()[1]['dino1']['state'],before)

    def test_insufficient_food_rejected_no_event(self):
        self.prepare()
        self.buy(quantity=2)
        count=len(self.store.get_events(self.wid))
        with self.assertRaises(ValueError):
            self.feed(3)
        self.assertEqual(len(self.store.get_events(self.wid)),count)

    def test_unknown_feed_category_rejected(self):
        self.prepare()
        self.buy()
        with self.assertRaises(ValueError):
            self.feed(1,'stones')

    def test_wrong_species_diet_rejected(self):
        self.prepare()
        self.buy(5,100,'veg','nublar','plants')
        with self.assertRaises(ValueError):
            self.feed(1,'plants')

    def test_zero_and_bool_quantity_rejected(self):
        self.state('nublar',land_rights='leased')
        for value in (0,-1,True,None,'1',100001):
            with self.assertRaises(ValueError):
                self.buy(value)

    def test_negative_and_bool_unit_price_rejected(self):
        self.state('nublar',land_rights='leased')
        for value in (0,-1,True,'100'):
            with self.assertRaises(ValueError):
                self.buy(1,value)

    def test_unknown_site_rejected(self):
        with self.assertRaises(ValueError):
            self.care.status('research_base')
        with self.assertRaises(ValueError):
            self.buy(site='research_base')

    def test_no_free_feed_for_other_island(self):
        self.prepare()
        self.state('sorna',land_rights='leased')
        self.buy(10,100,'sorna-feed','sorna','meat')
        with self.assertRaises(ValueError):
            self.feed(2)

    def test_deceased_animal_cannot_be_fed(self):
        self.prepare()
        self.buy()
        DinosaurLifecycle(self.g).health('dino1','deceased','wu','Record')
        with self.assertRaises(ValueError):
            self.feed()

    def test_expired_caretaker_cannot_feed(self):
        self.prepare()
        self.buy()
        self.state('wu',alive=False)
        with self.assertRaises(ValueError):
            self.feed()

    def test_feed_history_reports_last_game_day(self):
        self.prepare()
        self.buy()
        self.feed()
        self.g.m.advance(2)
        record=self.care.status('nublar')['animals'][0]
        self.assertEqual(record['days_since_feed'],2)
        self.assertTrue(record['feed_recorded'])
        self.assertFalse(record['welfare_verified'])

    def test_no_autofeed_after_time_advance(self):
        self.prepare()
        self.buy()
        before=self.care.status('nublar')['stock']
        self.g.m.advance(5)
        self.assertEqual(self.care.status('nublar')['stock'],before)
        self.assertEqual(self.care.status('nublar')['feeding_records'],0)

    def test_quarantine_relocation_same_island_lab(self):
        self.prepare()
        self.store.add_entity(self.wid,'second_lab','facility','Second Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        result=self.care.relocate_quarantine('dino1','second_lab','wu',
                                             'Authorized quarantine transfer')
        self.assertEqual(result['status'],'relocated')
        state=self.g.m.snapshot()[1]['dino1']['state']
        self.assertEqual(state['location_id'],'second_lab')
        self.assertEqual(state['housing'],'lab_quarantine')
        self.assertFalse(state['enclosure_placement_authorized'])

    def test_no_relocation_to_paddock(self):
        self.prepare()
        self.state('raptor_pen',status='active')
        with self.assertRaises(ValueError):
            self.care.relocate_quarantine('dino1','raptor_pen','wu','No')
        self.assertEqual(self.g.m.snapshot()[1]['dino1']['state']['location_id'],
                         'nublar_lab')

    def test_no_cross_island_transfer(self):
        self.prepare()
        self.store.add_entity(self.wid,'sorna_lab','facility','Sorna Lab',
            definition={'location_id':'sorna','park_role':'lab'},
            state={'status':'active'})
        with self.assertRaises(ValueError):
            self.care.relocate_quarantine('dino1','sorna_lab','wu','No')

    def test_same_lab_relocation_idempotent(self):
        self.prepare()
        self.assertEqual(self.care.relocate_quarantine(
            'dino1','nublar_lab','wu','No move')['status'],'unchanged')

    def test_separate_world_inventory(self):
        self.state('nublar',land_rights='leased')
        self.buy()
        world=create_scenario(self.store,'other')
        self.assertEqual(DinosaurCare(CommandGateway(self.store,world))
                         .status('nublar')['stock'],[])

    def test_executive_authority_required_for_purchase(self):
        self.state('nublar',land_rights='leased')
        self.state('player',alive=False)
        with self.assertRaises(ValueError):
            self.buy()
        self.assertEqual(self.care.status('nublar')['stock'],[])

    def test_feed_event_is_audited(self):
        self.prepare()
        self.buy()
        self.feed()
        event=next(e['payload'] for e in self.store.get_events(self.wid)
                   if e['event_type']=='dinosaur_feeding_recorded')
        self.assertTrue(event['stock_consumed'])
        self.assertFalse(event['health_changed'])

    def test_sqlite_restart_retains_stock_and_feeding(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'game.sqlite')
            st=WorldStore(path)
            try:
                world=create_scenario(st,'persist')
                g=CommandGateway(st,world)
                _,es=g.m.snapshot()
                site=es['nublar']
                site['state']['land_rights']='leased'
                with g.m.transaction():
                    g.m.save(site)
                DinosaurCare(g).purchase('nublar','fish',6,100,'food-fish')
            finally:
                st.close()
            st=WorldStore(path)
            try:
                report=DinosaurCare(CommandGateway(st,world)).status('nublar')
                self.assertEqual(report['stock'][0]['quantity'],6)
                self.assertEqual(report['stock'][0]['feed_type'],'fish')
            finally:
                st.close()
