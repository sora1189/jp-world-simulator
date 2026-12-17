"""08-12 game placement integration tests."""
import unittest
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.containment import Containment, CHECKS
from jp_core.power_grid import PowerGrid
from jp_core.dinosaur_care import DinosaurCare
from jp_core.dinosaur_welfare import DinosaurWelfare
from jp_core.paddock_operations import PaddockOperations


class PaddockTests(unittest.TestCase):
    def setUp(self):
        self.st=WorldStore(':memory:')
        self.addCleanup(self.st.close)
        self.wid=create_scenario(self.st,'paddock')
        self.g=CommandGateway(self.st,self.wid)
        self.p=PaddockOperations(self.g)

    def change(self,eid,**state):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[eid]
            e['state'].update(state)
            self.g.m.save(e)

    def animal(self,eid='d'):
        self.st.add_entity(self.wid,eid,'dinosaur','Dino',
            definition={'species_id':'velociraptor'},
            state={'alive':True,'health':'stable','site_id':'nublar',
                   'location_id':'lab2','housing':'lab_quarantine'})

    def prepare(self):
        self.g.m.hire('muldoon',0,'hire')
        self.change('nublar',land_rights='leased')
        self.change('raptor_pen',status='active')
        self.change('power',status='active')
        self.change('dept_security',status='active',head_id='muldoon')
        grid=PowerGrid(self.g)
        grid.generator('power',500)
        grid.connect('raptor_pen','power',50)
        for check in CHECKS:
            Containment(self.g).record('raptor_pen',check,'pass','muldoon','check')
        self.st.add_entity(self.wid,'lab2','facility','Lab',
            definition={'park_role':'lab','location_id':'nublar'},state={'status':'active'})
        self.animal()
        care=DinosaurCare(self.g)
        care.purchase('nublar','meat',10,100,'food')
        care.feed('d','meat',1,'muldoon','fed')
        self.p.configure('raptor_pen','velociraptor',1,'muldoon','plan')

    def row(self):
        return self.p.status('nublar')['paddocks'][0]

    def move(self,eid='d'):
        return self.p.transfer(eid,'raptor_pen','muldoon','move')

    def state(self,eid='d'):
        return self.g.m.snapshot()[1][eid]['state']

    def test_initial_read_only(self):
        before=self.g.m.conn.total_changes
        self.assertFalse(self.row()['game_placement_ready'])
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_ready(self):
        self.prepare()
        self.assertTrue(self.row()['game_placement_ready'])

    def test_transfer_and_occupancy(self):
        self.prepare()
        self.assertEqual(self.move()['status'],'transferred')
        self.assertEqual(self.state()['housing'],'paddock')
        self.assertEqual(self.row()['occupancy'],1)
        self.assertEqual(self.row()['free_slots'],0)
        self.assertFalse(self.row()['actual_physical_safety_verified'])

    def test_no_funds_or_count_change(self):
        self.prepare()
        before=self.g.m.snapshot()[1]['ingen']['state'].copy()
        self.move()
        self.assertEqual(before,self.g.m.snapshot()[1]['ingen']['state'])

    def test_duplicate_transfer(self):
        self.prepare()
        self.move()
        self.assertEqual(self.move()['status'],'unchanged')

    def test_full(self):
        self.prepare()
        self.move()
        self.animal('d2')
        DinosaurCare(self.g).feed('d2','meat',1,'muldoon','fed')
        with self.assertRaises(ValueError):
            self.move('d2')
        self.assertEqual(self.state('d2')['housing'],'lab_quarantine')

    def test_wrong_species_config(self):
        self.prepare()
        with self.assertRaises(ValueError):
            self.p.configure('raptor_pen','tyrannosaurus',1,'muldoon','plan')

    def test_wrong_species_transfer(self):
        self.prepare()
        self.st.add_entity(self.wid,'other','dinosaur','Other',
            definition={'species_id':'tyrannosaurus'},
            state={'alive':True,'health':'stable','site_id':'nublar',
                   'location_id':'lab2','housing':'lab_quarantine'})
        with self.assertRaises(ValueError):
            self.move('other')

    def test_invalid_capacity(self):
        self.prepare()
        for n in (0,True,-1,10001,'2'):
            with self.assertRaises(ValueError):
                self.p.configure('raptor_pen','velociraptor',n,'muldoon','plan')

    def test_power_loss(self):
        self.prepare()
        self.change('power',status='inactive')
        with self.assertRaises(ValueError):
            self.move()

    def test_expired_inspections(self):
        self.prepare()
        self.g.m.advance(8)
        with self.assertRaises(ValueError):
            self.move()

    def test_health(self):
        self.prepare()
        self.change('d',health='critical')
        with self.assertRaises(ValueError):
            self.move()

    def test_lost_land_rights(self):
        self.prepare()
        self.change('nublar',land_rights='unconfirmed')
        with self.assertRaises(ValueError):
            self.move()

    def test_welfare_after_move(self):
        self.prepare()
        self.move()
        self.assertEqual(DinosaurWelfare(self.g).review()['animals'][0]['flags'],[])
        self.change('power',status='inactive')
        row=DinosaurWelfare(self.g).review()['animals'][0]
        self.assertIn('paddock_conditions_unmet',row['flags'])
        self.assertEqual(row['attention'],'urgent_review')
        self.assertEqual(self.state()['housing'],'paddock')

    def test_return_even_after_failure(self):
        self.prepare()
        self.move()
        self.change('power',status='inactive')
        self.change('d',health='critical')
        self.assertEqual(self.p.return_to_lab('d','lab2','muldoon','return')['status'],'transferred')
        self.assertEqual(self.state()['housing'],'lab_quarantine')
        self.assertFalse(self.state()['enclosure_placement_authorized'])
        self.assertEqual(self.row()['occupancy'],0)

    def test_world_isolation(self):
        self.prepare()
        other=create_scenario(self.st,'other')
        self.assertIsNone(PaddockOperations(CommandGateway(self.st,other)).status('nublar')['paddocks'][0]['configuration'])

    def test_staff_lost(self):
        self.prepare()
        self.change('muldoon',alive=False)
        with self.assertRaises(ValueError):
            self.move()

    def test_executive_permission(self):
        self.prepare()
        self.change('player',alive=False)
        with self.assertRaises(ValueError):
            self.move()

    def test_cross_island(self):
        self.prepare()
        self.change('d',site_id='sorna')
        with self.assertRaises(ValueError):
            self.move()

    def test_no_automatic_transfer(self):
        self.prepare()
        self.g.m.advance(1)
        self.assertEqual(self.state()['housing'],'lab_quarantine')
