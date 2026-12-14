import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state,report as biology_report
from jp_core.dinosaur_lifecycle import DinosaurLifecycle
from jp_core.dinosaur_care import DinosaurCare
from jp_core.reproduction import founder,visible,public_state,daily_reproduction,discover,nests,report,developer_truth
from jp_core.veterinary import daily_veterinary


class ReproductionTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'reproduction')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.animal('mother')
        self.animal('father',sex='male',observed_sex='female')

    def animal(self,aid,**extra):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',site_id='nublar',location_id='raptor_pen',
                 housing='paddock',life_stage='adult',environment_ok=True,
                 enclosure_placement_authorized=True,growth_units=730)
        s.update(extra)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',definition={'species_id':'velociraptor'},state=s)

    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)

    def state(self,aid):
        return self.m.snapshot()[1][aid]['state']

    def tick(self,day=None,chance=0):
        with patch('jp_core.reproduction.score',return_value=chance):
            with self.m.transaction():
                daily_reproduction(self.m,day or self.day)

    def clutch(self):
        self.tick()
        return nests(self.m)[0]

    def hatch(self):
        n=self.clutch()
        self.tick(n['due_date'],chance=99)
        return n['nest_id']+'-1'

    def observe(self):
        with self.m.transaction():
            self.m.event(self.day,'animal_care_daily',{'animals':[{'site_id':'nublar','person_id':'wu'}]})
            with patch('jp_core.reproduction.score',return_value=0):
                discover(self.m,self.day)

    def test_founder_female(self):
        self.assertEqual(founder('x')['sex'],'female')
        self.assertTrue(founder('x')['discovered'])

    def test_founder_determinism(self):
        self.assertEqual(founder('x'),founder('x'))

    def test_sex_hidden(self):
        self.assertEqual(public_state(self.state('father'))['sex'],'female')
        self.assertNotIn('sex_change_trait',public_state(self.state('father')))

    def test_no_clutch_without_chance(self):
        self.tick(chance=99)
        self.assertEqual(nests(self.m),[])

    def test_lab_no_breeding(self):
        self.change('mother',housing='lab_quarantine')
        self.tick()
        self.assertEqual(nests(self.m),[])

    def test_juvenile_no_breeding(self):
        self.change('mother',life_stage='juvenile')
        self.tick()
        self.assertEqual(nests(self.m),[])

    def test_poor_health_no_breeding(self):
        self.change('mother',physical_condition=50)
        self.tick()
        self.assertEqual(nests(self.m),[])

    def test_sex_change_requires_trait(self):
        self.change('father',sex='female',sex_change_trait=False)
        self.change('mother',sex_change_trait=False)
        self.tick()
        self.assertEqual(nests(self.m),[])

    def test_sex_change_hidden(self):
        self.change('father',sex='female',sex_change_trait=True)
        self.change('mother',sex_change_trait=False)
        self.tick()
        self.assertEqual(self.state('father')['sex'],'male')
        self.assertEqual(public_state(self.state('father'))['sex'],'female')

    def test_clutch_pending(self):
        n=self.clutch()
        self.assertEqual(n['status'],'incubating')
        self.assertEqual(report(self.g)['observations'],[])

    def test_clutch_cooldown(self):
        self.clutch()
        self.tick()
        self.assertEqual(len(nests(self.m)),1)

    def test_hatch_hidden(self):
        aid=self.hatch()
        self.assertFalse(self.state(aid)['discovered'])
        self.assertEqual(self.state(aid)['generation'],2)
        self.assertEqual(self.state(aid)['parent_ids'],['mother','father'])
        self.assertEqual(self.state('ingen')['dinosaur_count'],0)
        self.assertEqual(developer_truth(self.g)['actual_living_count'],4)

    def test_public_views_hide_newborn(self):
        aid=self.hatch()
        self.assertNotIn(aid,[r['dinosaur_id'] for r in biology_report(self.g)['animals']])
        self.assertNotIn(aid,[r['dinosaur_id'] for r in DinosaurLifecycle(self.g).status()['dinosaurs']])
        self.assertNotIn(aid,[r['dinosaur_id'] for r in DinosaurCare(self.g).status()['animals']])

    def test_hidden_id_direct_lookup_does_not_reveal(self):
        aid=self.hatch()
        status=DinosaurLifecycle(self.g).status(aid)
        self.assertEqual(status['dinosaurs'],[])
        self.assertEqual(status['living_count'],0)

    def test_public_views_show_newborn_after_observation(self):
        aid=self.hatch()
        self.observe()
        self.assertIn(aid,[r['dinosaur_id'] for r in DinosaurLifecycle(self.g).status()['dinosaurs']])
        self.assertIn(aid,[r['dinosaur_id'] for r in biology_report(self.g)['animals']])
        self.assertIn(aid,[r['dinosaur_id'] for r in DinosaurCare(self.g).status()['animals']])

    def test_discovery_requires_observation(self):
        aid=self.hatch()
        with self.m.transaction():
            discover(self.m,self.day)
        self.assertFalse(self.state(aid)['discovered'])

    def test_discovery_registers_counts(self):
        aid=self.hatch()
        self.observe()
        self.assertTrue(self.state(aid)['discovered'])
        self.assertEqual(self.state('ingen')['dinosaur_count'],2)
        self.assertEqual(self.state('velociraptor')['population'],2)
        self.observe()
        self.assertEqual(self.state('ingen')['dinosaur_count'],2)

    def test_nest_discovery(self):
        self.clutch()
        self.observe()
        self.assertEqual(nests(self.m)[0]['discovered_date'],self.day)
        self.assertTrue(any(r['type']=='unexpected_nest_discovered' for r in report(self.g)['observations']))

    def test_incubation_lost(self):
        n=self.clutch()
        self.change('raptor_pen',status='inactive')
        self.tick(n['due_date'],chance=99)
        self.assertEqual(nests(self.m)[0]['status'],'lost')

    def test_no_duplicate_birth(self):
        n=self.clutch()
        self.tick(n['due_date'],chance=99)
        self.tick(n['due_date'],chance=99)
        self.assertEqual(developer_truth(self.g)['actual_living_count'],4)

    def test_hidden_death_does_not_decrement_known_count(self):
        aid=self.hatch()
        self.change(aid,physical_condition=0,nutrition=0,zero_condition_days=2)
        with self.m.transaction():
            daily_veterinary(self.m,self.day)
        self.assertFalse(self.state(aid)['alive'])
        self.assertEqual(self.state('ingen')['dinosaur_count'],0)

    def test_known_natural_death_decrements(self):
        aid=self.hatch()
        self.observe()
        self.change(aid,physical_condition=0,nutrition=0,zero_condition_days=2)
        with self.m.transaction():
            daily_veterinary(self.m,self.day)
        self.assertFalse(self.state(aid)['alive'])
        self.assertEqual(self.state('ingen')['dinosaur_count'],1)

    def test_world_isolation(self):
        self.clutch()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(nests(other.m),[])
        self.assertEqual(report(other)['observations'],[])

    def test_readonly(self):
        before=self.m.conn.total_changes
        report(self.g)
        developer_truth(self.g)
        self.assertEqual(before,self.m.conn.total_changes)
