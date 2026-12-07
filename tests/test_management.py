import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.management import Management


class ManagementTest(unittest.TestCase):
    def setUp(self):
        self.store = WorldStore(':memory:')
        self.w = create_scenario(self.store, 'A')
        self.m = Management(self.store, self.w)

    def tearDown(self):
        self.store.close()

    def state(self, entity='ingen'):
        return self.m.snapshot()[1][entity]['state']

    def test_receipts_and_duplicate(self):
        self.m.receipt(1000,'sale1','sales')
        with self.assertRaises(ValueError): self.m.receipt(1000,'sale1','sales')
        self.assertEqual(self.state()['cash_cents'],1_000_001_000)
        self.assertEqual(len(self.m.ledger()),1)

    def test_hiring_and_appointment(self):
        with self.assertRaises(ValueError): self.m.appoint('wu','dept_research')
        self.m.hire('wu',5000,'contract1')
        self.m.appoint('wu','dept_research')
        self.assertEqual(self.state()['staff_count'],13)
        self.assertEqual(self.state('dept_research')['head_id'],'wu')
        with self.assertRaises(ValueError): self.m.hire('wu',0,'contract2')
        self.assertEqual(self.state()['staff_count'],13)

    def test_stock_stop_and_resume(self):
        self.m.buy_stock('lab_supplies',3,100,'purchase1')
        self.m.start_project('research_specimen',3,1000,2,2)
        r = self.m.advance(3)
        self.assertEqual((r['advanced_days'],r['stop_reason']),(1,'insufficient_resources'))
        self.assertEqual(self.state()['inventory']['lab_supplies'],1)
        self.m.buy_stock('lab_supplies',3,100,'purchase2')
        self.assertEqual(self.m.advance(3)['advanced_days'],2)
        self.assertEqual(self.state()['inventory']['lab_supplies'],0)
        self.assertEqual(self.state('research_specimen')['status'],'completed')

    def test_land_contract_and_build(self):
        self.m.record_land_agreement('nublar','leased',100000,'lease1')
        self.m.buy_stock('building_materials',5,100,'stock1')
        self.m.start_project('power',2,1000,1,2)
        self.m.advance(2)
        self.assertEqual(self.state('power')['status'],'active')
        self.assertEqual(self.state()['inventory']['building_materials'],1)
        with self.assertRaises(ValueError): self.m.record_land_agreement('nublar','owned',100,'lease2')

    def test_purchase_rollback(self):
        before = self.state().copy()
        with self.assertRaises(ValueError): self.m.buy_stock('lab_supplies',100000000,100000,'bad')
        self.assertEqual(before,self.state())
        self.assertEqual(self.m.ledger(),[])

    def test_365_day_ledger_reconciles(self):
        self.m.receipt(10000,'capital1','equity')
        r = self.m.advance(365)
        self.assertEqual(r['advanced_days'],365)
        self.assertEqual(r['current_date'],'1986-01-01')
        rows = self.m.ledger()
        self.assertEqual(len(rows),366)
        self.assertEqual(1_000_000_000+sum(e['delta_cents'] for e in rows),self.state()['cash_cents'])
        self.assertEqual(self.state()['cash_cents'],1_000_010_000-72_000_000-36_500_000)
        for a,b in zip(rows,rows[1:]): self.assertEqual(a['cash_cents'],b['before_cents'])
