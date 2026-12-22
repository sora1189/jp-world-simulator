import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.simulation import Simulation
from jp_core.dinosaur_biology import initial_state, daily_biology, report
from jp_core.dinosaur_care import DinosaurCare
from jp_core.dinosaur_welfare import DinosaurWelfare


class BiologyTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'biology')
        self.g=CommandGateway(self.st,self.wid)
        self.g.m.hire('wu',0,'hire')
        self.change('nublar',land_rights='leased')
        self.st.add_entity(self.wid,'lab2','facility','Lab',
            definition={'park_role':'lab','location_id':'nublar'},state={'status':'active'})
        self.animal('d')
        self.care=DinosaurCare(self.g)

    def animal(self,eid,species='velociraptor'):
        s=initial_state(self.g.context()['date'])
        s.update(alive=True,health='stable',site_id='nublar',location_id='lab2',housing='lab_quarantine')
        self.st.add_entity(self.wid,eid,'dinosaur','Animal',
                           definition={'species_id':species},state=s)

    def change(self,eid,**values):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[eid]
            e['state'].update(values)
            self.g.m.save(e)

    def state(self,eid='d'):
        return self.g.m.snapshot()[1][eid]['state']

    def feed(self,units=2):
        self.care.purchase('nublar','meat',units,100,'food-'+self.g.context()['date'])
        self.care.feed('d','meat',units,'wu','ration')

    def test_standard_daily_age(self):
        self.g.m.advance(1)
        self.assertEqual(self.state()['age_days'],1)

    def test_hunger_and_nutrition(self):
        self.g.m.advance(1)
        self.assertEqual(self.state()['hunger'],12)
        self.assertEqual(self.state()['nutrition'],95)

    def test_ration_consumed_once(self):
        self.feed()
        self.g.m.advance(1)
        self.assertEqual(self.state()['daily_ration_received'],2)
        self.assertEqual(self.state()['hunger'],0)
        self.g.m.advance(1)
        self.assertEqual(self.state()['daily_ration_received'],0)
        self.assertEqual(self.state()['hunger'],12)

    def test_multiple_rations(self):
        self.care.purchase('nublar','meat',5,100,'food')
        self.care.feed('d','meat',1,'wu','first')
        self.care.feed('d','meat',2,'wu','second')
        self.g.m.advance(1)
        self.assertEqual(self.state()['daily_ration_received'],3)

    def test_species_ration_differs(self):
        self.animal('large','tyrannosaurus')
        self.g.m.advance(1)
        self.assertGreater(self.state('large')['daily_ration_required'],self.state()['daily_ration_required'])

    def test_environment_stress(self):
        self.change('lab2',status='inactive')
        self.g.m.advance(1)
        self.assertEqual(self.state()['stress'],12)
        self.assertFalse(self.state()['environment_ok'])

    def test_environment_recovery(self):
        self.change('d',stress=20)
        self.g.m.advance(1)
        self.assertEqual(self.state()['stress'],16)

    def test_condition_decline(self):
        self.change('d',nutrition=20,stress=80)
        self.g.m.advance(1)
        self.assertLess(self.state()['physical_condition'],100)
        self.assertEqual(self.state()['health'],'stable')

    def test_recovery(self):
        self.change('d',physical_condition=70,hunger=20,nutrition=90)
        self.feed()
        self.g.m.advance(1)
        self.assertEqual(self.state()['physical_condition'],72)
        self.assertEqual(self.state()['hunger'],0)

    def test_growth_halts_when_malnourished(self):
        self.change('d',nutrition=20)
        self.g.m.advance(1)
        self.assertEqual(self.state()['growth_units'],0)

    def test_stage_transition(self):
        self.change('d',growth_units=29)
        self.feed()
        self.g.m.advance(1)
        self.assertEqual(self.state()['life_stage'],'juvenile')

    def test_adult_cap(self):
        self.change('d',growth_units=729)
        self.feed(3)
        self.g.m.advance(1)
        self.assertEqual(self.state()['life_stage'],'adult')
        self.assertEqual(self.state()['growth_percent'],100)

    def test_deceased_not_updated(self):
        self.change('d',alive=False,health='deceased')
        before=self.state()
        self.g.m.advance(1)
        self.assertEqual(before,self.state())

    def test_no_automatic_death(self):
        self.change('d',physical_condition=1,nutrition=0,stress=100)
        self.g.m.advance(1)
        self.assertEqual(self.state()['physical_condition'],0)
        self.assertTrue(self.state()['alive'])

    def test_welfare_flags(self):
        self.change('d',physical_condition=20,nutrition=20,hunger=80,stress=80)
        row=DinosaurWelfare(self.g).review()['animals'][0]
        self.assertIn('physical_condition_critical',row['flags'])
        self.assertIn('nutrition_low',row['flags'])
        self.assertEqual(row['attention'],'urgent_review')

    def test_blocked_day(self):
        self.change('ingen',cash_cents=0)
        before=self.state()
        self.assertEqual(self.g.m.advance(1)['advanced_days'],0)
        self.assertEqual(self.state(),before)

    def test_rollback(self):
        before=self.g.m.snapshot()
        with patch.object(type(self.g.m),'after_day',side_effect=RuntimeError('failure')):
            with self.assertRaises(RuntimeError):
                self.g.m.advance(1)
        self.assertEqual(self.g.m.snapshot(),before)

    def test_duplicate_day(self):
        self.g.m.advance(1)
        before=self.state()
        with self.g.m.transaction():
            daily_biology(self.g.m,self.g.context()['date'])
        self.assertEqual(before,self.state())

    def test_plain_simulation_path(self):
        Simulation(self.st,self.wid).advance(1)
        self.assertEqual(self.state()['age_days'],1)

    def test_readonly_report(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(report(self.g)['animals'][0]['dinosaur_id'],'d')
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_other_world_unchanged(self):
        other=create_scenario(self.st,'other')
        before=self.st.get_world(other)
        self.g.m.advance(1)
        self.assertEqual(before,self.st.get_world(other))

    def test_split_advance_equivalence(self):
        self.g.m.advance(3)
        a=self.state()
        self.assertEqual(a['age_days'],3)
        self.assertEqual(a['hunger'],36)
        self.assertEqual(a['nutrition'],85)
