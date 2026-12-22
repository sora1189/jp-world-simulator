"""Executive override tests: isolated fictional worlds, no external AI."""
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.paddock_operations import PaddockOperations


class ForceReleaseTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'override-test')
        self.g=CommandGateway(self.store,self.world)
        self.store.add_entity(self.world,'test_raptor','dinosaur','Test raptor',
                              definition={'species_id':'velociraptor'},
                              state={'alive':True,'health':'unknown','site_id':'nublar',
                                     'location_id':'lab_initial','housing':'lab_quarantine'})
        self.paddocks=PaddockOperations(self.g)

    def test_unfinished_fence_does_not_block_force_release(self):
        before=self.paddocks.status('nublar')
        row=next(x for x in before['paddocks'] if x['enclosure_id']=='raptor_pen')
        self.assertFalse(row['game_placement_ready'])
        result=self.paddocks.force_release('test_raptor','raptor_pen','経営者の強行指示')
        self.assertEqual(result['status'],'released_at_risk')
        self.assertTrue(result['warnings'])
        _,entities=self.g.m.snapshot()
        state=entities['test_raptor']['state']
        self.assertEqual(state['location_id'],'raptor_pen')
        self.assertTrue(state['executive_override'])
        self.assertFalse(state['welfare_verified'])
        self.assertEqual(len([e for e in self.store.get_events(self.world)
                              if e['event_type']=='dinosaur_force_released']),1)

    def test_missing_dinosaur_cannot_be_invented(self):
        with self.assertRaises(ValueError):
            self.paddocks.force_release('fictional','raptor_pen','強行指示')
        self.assertFalse(any(e['event_type']=='dinosaur_force_released'
                             for e in self.store.get_events(self.world)))

    def test_wrong_island_is_not_teleportation(self):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            animal=entities['test_raptor']
            animal['state']['site_id']='sorna'
            self.g.m.save(animal)
        with self.assertRaises(ValueError):
            self.paddocks.force_release('test_raptor','raptor_pen','強行指示')


if __name__=='__main__':
    unittest.main()
