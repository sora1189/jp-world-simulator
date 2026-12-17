import unittest
from unittest.mock import patch
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dinosaur_biology import initial_state
from jp_core.reproduction import founder
from jp_core.ecosystem_interactions import daily_ecosystem,report,category

class EcosystemTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'ecosystem')
        self.g=CommandGateway(self.st,self.wid)
        self.m=self.g.m
        self.day=self.g.context()['date']
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.animal('pred','velociraptor')

    def animal(self,aid,species,**extra):
        s=initial_state(self.day)
        s.update(founder(aid))
        s.update(alive=True,health='stable',housing='paddock',site_id='nublar',
                 location_id='raptor_pen',life_stage='adult',
                 enclosure_placement_authorized=True,environment_ok=True)
        s.update(extra)
        self.st.add_entity(self.wid,aid,'dinosaur','Dino',definition={'species_id':species},state=s)

    def change(self,aid,**kw):
        with self.m.transaction():
            _,es=self.m.snapshot()
            e=es[aid]
            e['state'].update(kw)
            self.m.save(e)

    def state(self,aid='pred'):
        return self.m.snapshot()[1][aid]['state']

    def tick(self,chance=99):
        with patch('jp_core.ecosystem_interactions.score',return_value=chance):
            with self.m.transaction():
                return daily_ecosystem(self.m,self.day)

    def incidents(self):
        return [x for x in self.st.get_events(self.wid) if x['event_type']=='ecosystem_daily']

    def test_predator_category(self):
        self.assertEqual(category('velociraptor'),'predator')

    def test_herbivore_category(self):
        self.assertEqual(category('gallimimus'),'herbivore')

    def test_other_category(self):
        self.assertEqual(category('fictional'),'other')

    def test_no_prey_no_attack(self):
        self.tick(0)
        self.assertEqual(self.state()['physical_condition'],100)

    def test_predator_prey_attack(self):
        self.animal('prey','gallimimus')
        self.tick(0)
        self.assertEqual(self.state('prey')['physical_condition'],94)
        self.assertEqual(self.state('prey')['stress'],8)

    def test_pressure_on_prey(self):
        self.animal('prey','gallimimus')
        self.tick(0)
        self.assertGreater(self.state('prey')['predator_pressure'],0)

    def test_pressure_on_predator(self):
        self.animal('prey','gallimimus')
        self.tick(0)
        self.assertGreater(self.state()['hunting_pressure'],0)

    def test_attack_chance_gate(self):
        self.animal('prey','gallimimus')
        self.tick()
        self.assertEqual(self.state('prey')['physical_condition'],100)

    def test_no_same_species_attack(self):
        self.animal('other','velociraptor')
        self.tick(0)
        self.assertEqual(self.state('other')['physical_condition'],100)

    def test_predator_not_prey(self):
        self.animal('other','tyrannosaurus')
        self.tick(0)
        self.assertEqual(self.state('other')['physical_condition'],100)

    def test_juvenile_cannot_attack(self):
        self.change('pred',life_stage='juvenile')
        self.animal('prey','gallimimus')
        self.tick(0)
        self.assertEqual(self.state('prey')['physical_condition'],100)

    def test_herd_protection(self):
        for i in range(3): self.animal('prey'+str(i),'gallimimus')
        self.tick(0)
        self.assertEqual(sum(100-self.state('prey'+str(i))['physical_condition']
            for i in range(3)),3)

    def test_one_attack_per_predator(self):
        for i in range(3): self.animal('prey'+str(i),'gallimimus')
        self.tick(0)
        acts=[x for x in self.incidents()[0]['payload']['incidents']
              if x['type']=='predation_attempt']
        self.assertEqual(len(acts),1)

    def test_competition(self):
        self.animal('b','velociraptor')
        self.tick(0)
        self.assertGreater(self.state()['competition_pressure'],0)

    def test_competition_stress(self):
        self.animal('b','velociraptor')
        self.tick(0)
        self.assertGreater(self.state()['stress'],0)

    def test_competition_chance_gate(self):
        self.animal('b','velociraptor')
        self.tick()
        self.assertEqual(self.state()['competition_pressure'],0)

    def test_no_feed_stock_change(self):
        self.animal('b','velociraptor')
        self.tick(0)
        self.assertFalse(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE name='dinosaur_feed_log'").fetchone())

    def test_hidden_prey_no_public_incident(self):
        self.animal('prey','gallimimus',origin='natural',discovered=False)
        self.tick(0)
        self.assertEqual(self.incidents(),[])
        self.assertEqual(self.state('prey')['physical_condition'],94)

    def test_hidden_predator_no_public_incident(self):
        self.change('pred',origin='natural',discovered=False)
        self.animal('prey','gallimimus')
        self.tick(0)
        self.assertEqual(self.incidents(),[])

    def test_known_attack_public(self):
        self.animal('prey','gallimimus')
        self.tick(0)
        result=self.incidents()[0]['payload']['incidents'][0]
        self.assertEqual(result['predator_id'],'pred')
        self.assertEqual(result['prey_id'],'prey')

    def test_hidden_excluded_from_report(self):
        self.animal('secret','gallimimus',origin='natural',discovered=False)
        self.tick()
        self.assertNotIn('secret',[x['dinosaur_id'] for x in report(self.g)['animals']])

    def test_report_read_only(self):
        changes=self.m.conn.total_changes
        self.assertTrue(report(self.g)['read_only'])
        self.assertEqual(changes,self.m.conn.total_changes)

    def test_deceased_excluded(self):
        self.animal('prey','gallimimus',alive=False)
        self.tick(0)
        self.assertNotIn('ecosystem_last_day',self.state('prey'))

    def test_lab_excluded(self):
        self.animal('prey','gallimimus',housing='lab_quarantine')
        self.tick(0)
        self.assertNotIn('ecosystem_last_day',self.state('prey'))

    def test_inactive_enclosure(self):
        self.animal('prey','gallimimus')
        self.change('raptor_pen',status='inactive')
        self.tick(0)
        self.assertEqual(self.state('prey')['physical_condition'],100)

    def test_world_isolation(self):
        self.tick()
        other=CommandGateway(self.st,create_scenario(self.st,'other'))
        self.assertEqual(report(other)['animals'],[])

    def test_idempotent(self):
        self.animal('prey','gallimimus')
        self.tick(0)
        before=self.m.snapshot()
        count=len(self.st.get_events(self.wid))
        self.tick(0)
        self.assertEqual(before,self.m.snapshot())
        self.assertEqual(count,len(self.st.get_events(self.wid)))

    def test_advance_hook(self):
        self.m.advance(1)
        self.assertEqual(self.state()['ecosystem_last_day'],self.g.context()['date'])
