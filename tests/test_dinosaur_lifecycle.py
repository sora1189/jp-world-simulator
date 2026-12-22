"""08-07: explicitly approved game births, no automatic unsafe placement."""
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


class DinosaurLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'animal')
        self.g=CommandGateway(self.store,self.world)
        self.life=DinosaurLifecycle(self.g)

    def change(self,id,**changes):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            ent=entities[id]
            ent['state'].update(changes)
            self.g.m.save(ent)

    def setup_embryo(self,quantity=2):
        self.g.m.hire('wu',0,'hire-wu')
        self.store.add_entity(self.world,'nublar_lab','facility','Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        for stage,tid in STAGES:
            self.change(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Evidence '+stage)
        b=EmbryoBatches(self.g)
        b.create('batch','velociraptor','nublar','nublar_lab','wu',
                 quantity,'Hatch planning')
        b.decide('batch','approve')
        i=EmbryoInventory(self.g)
        for ix in range(quantity):
            embryo='e'+str(ix+1)
            i.register(embryo,'batch','wu','Lab note')
            i.transition(embryo,'incubating','wu','Lab note')
            i.transition(embryo,'viability_review','wu','Lab note')

    def hatch(self,embryo='e1',animal='d1'):
        return self.life.hatch(embryo,animal,'wu','Observed hatch')

    def test_initial_read_only_no_schema(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(self.life.status()['dinosaurs'],[])
        self.assertFalse(self.life._exists())
        self.assertEqual(self.g.m.conn.total_changes,before)

    def test_cannot_hatch_without_embryo(self):
        with self.assertRaises(ValueError):
            self.hatch()
        self.assertFalse(self.life._exists())

    def test_unreviewed_embryo_cannot_hatch(self):
        self.setup_embryo()
        with self.assertRaises(ValueError):
            self.hatch('nobody','d1')

    def test_hatch_increments_both_populations(self):
        self.setup_embryo()
        result=self.hatch()
        self.assertEqual(result['status'],'hatch_recorded')
        entities=self.g.m.snapshot()[1]
        self.assertEqual(entities['velociraptor']['state']['population'],1)
        self.assertEqual(entities['ingen']['state']['dinosaur_count'],1)

    def test_identity_species_origin_and_quarantine(self):
        self.setup_embryo()
        self.hatch()
        d=self.g.m.snapshot()[1]['d1']
        self.assertEqual(d['entity_type'],'dinosaur')
        self.assertEqual(d['definition']['origin_embryo_id'],'e1')
        self.assertEqual(d['definition']['species_id'],'velociraptor')
        self.assertEqual(d['state']['housing'],'lab_quarantine')
        self.assertEqual(d['state']['location_id'],'nublar_lab')
        self.assertFalse(d['state']['enclosure_placement_authorized'])

    def test_double_hatch_same_embryo_blocked(self):
        self.setup_embryo()
        self.hatch()
        with self.assertRaises(ValueError):
            self.hatch('e1','d2')
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],1)

    def test_dinosaur_id_reuse_blocked(self):
        self.setup_embryo()
        self.hatch()
        with self.assertRaises(ValueError):
            self.hatch('e2','d1')

    def test_collision_with_existing_entity_id_blocked(self):
        self.setup_embryo()
        with self.assertRaises(ValueError):
            self.hatch('e1','power')

    def test_hatched_embryo_cannot_change_state(self):
        self.setup_embryo()
        self.hatch()
        with self.assertRaises(ValueError):
            EmbryoInventory(self.g).transition('e1','nonviable','wu','Note')

    def test_two_independent_hatches(self):
        self.setup_embryo()
        self.hatch()
        self.hatch('e2','d2')
        self.assertEqual(self.life.status()['living_count'],2)
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],2)

    def test_no_auto_birth_with_game_days(self):
        self.setup_embryo()
        self.g.m.advance(14)
        self.assertEqual(self.life.status()['living_count'],0)

    def test_no_dossier_blocks_hatch(self):
        self.setup_embryo()
        self.change('tech_hatch',status='unavailable')
        with self.assertRaises(ValueError):
            self.hatch()
        self.assertEqual(self.life.status()['living_count'],0)

    def test_inactive_lab_blocks_hatch(self):
        self.setup_embryo()
        self.change('nublar_lab',status='building')
        with self.assertRaises(ValueError):
            self.hatch()

    def test_unavailable_scientist_blocks_hatch(self):
        self.setup_embryo()
        self.change('wu',alive=False)
        with self.assertRaises(ValueError):
            self.hatch()

    def test_health_updates_without_count_change(self):
        self.setup_embryo()
        self.hatch()
        self.life.health('d1','stable','wu','Veterinary visual note')
        self.assertEqual(self.g.m.snapshot()[1]['d1']['state']['health'],'stable')
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],1)

    def test_health_status_idempotent(self):
        self.setup_embryo()
        self.hatch()
        self.assertEqual(self.life.health('d1','unknown','wu','Note')['status'],
                         'unchanged')

    def test_deceased_reduces_counts_exactly_once(self):
        self.setup_embryo()
        self.hatch()
        self.life.health('d1','deceased','wu','Recorded loss')
        es=self.g.m.snapshot()[1]
        self.assertEqual(es['ingen']['state']['dinosaur_count'],0)
        self.assertEqual(es['velociraptor']['state']['population'],0)
        with self.assertRaises(ValueError):
            self.life.health('d1','deceased','wu','Again')
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],0)

    def test_unknown_health_rejected(self):
        self.setup_embryo()
        self.hatch()
        for bad in ('hatching','',True,None):
            with self.assertRaises(ValueError):
                self.life.health('d1',bad,'wu','Note')

    def test_dead_animal_never_reactivated(self):
        self.setup_embryo()
        self.hatch()
        self.life.health('d1','deceased','wu','Record')
        with self.assertRaises(ValueError):
            self.life.health('d1','stable','wu','Revive')

    def test_living_animal_cannot_be_housed_in_enclosure_automatically(self):
        self.setup_embryo()
        self.hatch()
        item=self.life.status('d1')['dinosaurs'][0]
        self.assertFalse(item['state']['enclosure_placement_authorized'])
        self.assertEqual(item['state']['housing'],'lab_quarantine')

    def test_world_isolation(self):
        self.setup_embryo()
        self.hatch()
        other=create_scenario(self.store,'other')
        self.assertEqual(DinosaurLifecycle(CommandGateway(self.store,other))
                         .status()['living_count'],0)

    def test_event_provenance(self):
        self.setup_embryo()
        self.hatch()
        ev=next(e['payload'] for e in self.store.get_events(self.world)
                if e['event_type']=='dinosaur_hatch_attested')
        self.assertTrue(ev['human_attested'])
        self.assertFalse(ev['auto_hatching'])
        self.assertFalse(ev['enclosure_released'])

    def test_executive_authority_required(self):
        self.setup_embryo()
        self.change('player',alive=False)
        with self.assertRaises(ValueError):
            self.hatch()
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],0)

    def test_reopen_persists_hatched_population(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'game.sqlite')
            st=WorldStore(path)
            try:
                wid=create_scenario(st,'persist')
                g=CommandGateway(st,wid)
                g.m.hire('wu',0,'hire')
                st.add_entity(wid,'nublar_lab','facility','Lab',
                    definition={'location_id':'nublar','park_role':'lab'},
                    state={'status':'active'})
                for stage,tid in STAGES:
                    _,es=g.m.snapshot()
                    tech=es[tid]
                    tech['state']['status']='available'
                    with g.m.transaction():
                        g.m.save(tech)
                    DinoResearch(g).record('velociraptor',stage,'wu','Evidence '+stage)
                b=EmbryoBatches(g)
                b.create('batch','velociraptor','nublar','nublar_lab','wu',1,'Plan')
                b.decide('batch','approve')
                inventory=EmbryoInventory(g)
                inventory.register('embryo','batch','wu','Lab')
                inventory.transition('embryo','incubating','wu','Lab')
                inventory.transition('embryo','viability_review','wu','Lab')
                DinosaurLifecycle(g).hatch('embryo','dino','wu','Observation')
            finally:
                st.close()
            st=WorldStore(path)
            try:
                g=CommandGateway(st,wid)
                self.assertEqual(DinosaurLifecycle(g).status()['living_count'],1)
                self.assertEqual(g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],1)
            finally:
                st.close()
