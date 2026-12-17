import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.dinosaur_care import DinosaurCare
from jp_core.feed_procurement import configure, daily_procurement, report


class FeedProcurementTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'procurement')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.m.hire('wu',0,'hire')
        self.change('nublar',land_rights='leased')
        self.change('dept_logistics',status='active',head_id='wu')
        self.st.add_entity(self.wid,'lab2','facility','Lab',
            definition={'park_role':'lab','location_id':'nublar'},state={'status':'active'})
        s=initial_state(self.g.context()['date'])
        s.update(alive=True,health='stable',site_id='nublar',location_id='lab2',housing='lab_quarantine')
        self.st.add_entity(self.wid,'d','dinosaur','Dino',definition={'species_id':'velociraptor'},state=s)
        self.care=DinosaurCare(self.g)

    def change(self,eid,**values):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[eid]
            e['state'].update(values)
            self.m.save(e)

    def config(self,budget=1000,lead=2):
        return configure(self.g,'nublar','meat',5,100,budget,lead)

    def rows(self):
        return report(self.g)['orders']

    def test_no_policy(self):
        self.m.advance(1)
        self.assertEqual(self.rows(),[])

    def test_order_paid_not_delivered(self):
        self.config()
        self.m.advance(1)
        self.assertEqual(self.rows()[0]['quantity'],5)
        self.assertEqual(self.rows()[0]['cost'],500)
        self.assertEqual(self.care.status()['stock'],[])
        self.assertEqual(report(self.g)['policies'][0]['remaining_budget'],500)

    def test_delivery_delay(self):
        self.config()
        self.m.advance(2)
        self.assertIsNone(self.rows()[0]['delivered_date'])
        self.m.advance(1)
        self.assertIsNotNone(self.rows()[0]['delivered_date'])
        self.assertEqual(self.care.status()['stock'][0]['quantity'],5)

    def test_in_transit_prevents_duplicate(self):
        self.config()
        self.m.advance(2)
        self.assertEqual(len(self.rows()),1)

    def test_budget_caps_order(self):
        self.config(200)
        self.m.advance(1)
        self.assertEqual(self.rows()[0]['quantity'],2)
        self.assertEqual(report(self.g)['policies'][0]['remaining_budget'],0)

    def test_zero_budget(self):
        self.config(0)
        self.m.advance(1)
        self.assertEqual(self.rows(),[])

    def test_stock_reduces_order(self):
        self.config()
        self.care.purchase('nublar','meat',3,100,'manual')
        self.m.advance(1)
        self.assertEqual(self.rows()[0]['quantity'],2)

    def test_no_living_demand(self):
        self.config()
        self.change('d',alive=False)
        self.m.advance(1)
        self.assertEqual(self.rows(),[])

    def test_inactive_logistics(self):
        self.config()
        self.change('dept_logistics',status='inactive')
        self.m.advance(1)
        self.assertEqual(self.rows(),[])

    def test_dead_head(self):
        self.config()
        self.change('wu',alive=False)
        self.m.advance(1)
        self.assertEqual(self.rows(),[])

    def test_busy_head(self):
        self.config()
        with self.m.transaction():
            daily_procurement(self.m,self.g.context()['date'],{'wu'})
        self.assertEqual(self.rows(),[])

    def test_delivery_without_head(self):
        self.config(500,1)
        self.m.advance(1)
        self.change('wu',alive=False)
        self.m.advance(1)
        self.assertIsNotNone(self.rows()[0]['delivered_date'])

    def test_land_loss_delays_delivery(self):
        self.config(500,1)
        self.m.advance(1)
        self.change('nublar',land_rights='unconfirmed')
        self.m.advance(1)
        self.assertIsNone(self.rows()[0]['delivered_date'])
        self.change('nublar',land_rights='leased')
        self.m.advance(1)
        self.assertIsNotNone(self.rows()[0]['delivered_date'])

    def test_duplicate_day(self):
        self.config()
        self.m.advance(1)
        before=self.rows()
        with self.m.transaction():
            daily_procurement(self.m,self.g.context()['date'])
        self.assertEqual(before,self.rows())

    def test_invalid_config(self):
        for args in ((0,100,500,1),(5,0,500,1),(5,100,-1,1),(5,100,500,0),(True,100,500,1)):
            with self.assertRaises(ValueError):
                configure(self.g,'nublar','meat',*args)

    def test_land_rights_required(self):
        with self.assertRaises(ValueError):
            configure(self.g,'sorna','meat',5,100,500,1)

    def test_readonly(self):
        before=self.m.conn.total_changes
        report(self.g)
        self.assertEqual(before,self.m.conn.total_changes)

    def test_world_isolation(self):
        self.config()
        self.m.advance(1)
        other=create_scenario(self.st,'other')
        self.assertEqual(report(CommandGateway(self.st,other))['orders'],[])

    def test_finance_ledger(self):
        self.config()
        self.m.advance(1)
        events=[e['payload'] for e in self.st.get_events(self.wid)
                if e['event_type']=='cash_transaction' and e['payload']['category']=='animal_feed_order']
        self.assertEqual(len(events),1)
        self.assertEqual(events[0]['delta_cents'],-500)

    def test_rollback(self):
        self.config()
        before=self.m.snapshot()
        with patch('jp_core.management.Management.post',side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):
                self.m.advance(1)
        self.assertEqual(before,self.m.snapshot())
        self.assertEqual(self.rows(),[])

    def test_budget_reauthorization(self):
        self.config(100)
        self.m.advance(1)
        self.assertEqual(report(self.g)['policies'][0]['remaining_budget'],0)
        self.config(400)
        self.m.advance(1)
        self.assertEqual(sum(x['quantity'] for x in self.rows()),5)

    def test_delivery_no_second_payment(self):
        self.config(500,1)
        self.m.advance(2)
        events=[e for e in self.st.get_events(self.wid)
                if e['event_type']=='cash_transaction' and e['payload']['category']=='animal_feed_order']
        self.assertEqual(len(events),1)
