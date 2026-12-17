"""08-06 attested specimen ledger, no dinosaur creation."""
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch, STAGES
from jp_core.embryo_batches import EmbryoBatches
from jp_core.embryo_inventory import EmbryoInventory


class EmbryoInventoryTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'specimen-test')
        self.g=CommandGateway(self.store,self.wid)
        self.inventory=EmbryoInventory(self.g)

    def state(self,eid,**updates):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[eid]
            e['state'].update(updates)
            self.g.m.save(e)

    def prepare(self,quantity=2):
        self.g.m.hire('wu',0,'specimen-employee')
        self.store.add_entity(self.wid,'nublar_lab','facility','Nublar Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        for stage,tid in STAGES:
            self.state(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu','Review '+stage)
        batches=EmbryoBatches(self.g)
        batches.create('batch1','velociraptor','nublar','nublar_lab',
                       'wu',quantity,'Preparation')
        batches.decide('batch1','approve')

    def register(self,id='e1'):
        return self.inventory.register(id,'batch1','wu','Lab ledger entry')

    def move(self,target,id='e1'):
        return self.inventory.transition(id,target,'wu','Observed update')

    def test_initial_readonly_no_table(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(self.inventory.status()['specimens'],[])
        self.assertEqual(before,self.g.m.conn.total_changes)
        self.assertFalse(self.inventory._exists())

    def test_requires_approved_batch(self):
        self.g.m.hire('wu',0,'employee')
        with self.assertRaises(ValueError):
            self.register()
        self.assertFalse(self.inventory._exists())

    def test_register_stores_identity(self):
        self.prepare()
        self.register()
        row=self.inventory.status()['specimens'][0]
        self.assertEqual(row['embryo_id'],'e1')
        self.assertEqual(row['species_id'],'velociraptor')
        self.assertEqual(row['site_id'],'nublar')
        self.assertEqual(row['state'],'registered')

    def test_quantity_limit(self):
        self.prepare(quantity=1)
        self.register()
        with self.assertRaises(ValueError):
            self.register('e2')
        self.assertEqual(self.inventory.status()['record_count'],1)

    def test_same_id_rejected(self):
        self.prepare()
        self.register()
        with self.assertRaises(ValueError):
            self.register()

    def test_registered_to_incubating(self):
        self.prepare()
        self.register()
        self.assertEqual(self.move('incubating')['status'],'incubating')

    def test_incubating_to_review(self):
        self.prepare()
        self.register()
        self.move('incubating')
        self.assertEqual(self.move('viability_review')['status'],
                         'viability_review')

    def test_review_not_hatch(self):
        self.prepare()
        self.register()
        self.move('incubating')
        self.move('viability_review')
        report=self.inventory.status()
        self.assertFalse(report['hatching_authorized'])
        self.assertEqual(report['living_dinosaurs_created'],0)

    def test_nonviable_terminal(self):
        self.prepare()
        self.register()
        self.move('nonviable')
        with self.assertRaises(ValueError):
            self.move('incubating')

    def test_cannot_skip_stage(self):
        self.prepare()
        self.register()
        with self.assertRaises(ValueError):
            self.move('viability_review')

    def test_idempotent_state(self):
        self.prepare()
        self.register()
        self.assertEqual(self.move('registered')['status'],'unchanged')

    def test_unrecognized_state_rejected(self):
        self.prepare()
        self.register()
        for target in ('hatched','',None,True):
            with self.assertRaises(ValueError):
                self.move(target)

    def test_plan_and_population_unchanged(self):
        self.prepare()
        before=self.g.m.snapshot()
        self.register()
        self.move('incubating')
        self.assertEqual(before,self.g.m.snapshot())
        self.assertEqual(EmbryoBatches(self.g).status()['batches'][0]['status'],
                         'approved')

    def test_facility_inactive_blocks_transition(self):
        self.prepare()
        self.register()
        self.state('nublar_lab',status='building')
        with self.assertRaises(ValueError):
            self.move('incubating')

    def test_nonviable_can_be_recorded_when_lab_inactive(self):
        self.prepare()
        self.register()
        self.state('nublar_lab',status='building')
        self.assertEqual(self.move('nonviable')['status'],'nonviable')

    def test_bad_evidence_rejected(self):
        self.prepare()
        for note in ('',' ',None,'x'*501):
            with self.assertRaises(ValueError):
                self.inventory.register('e1','batch1','wu',note)

    def test_active_scientist_required_again(self):
        self.prepare()
        self.state('wu',alive=False)
        with self.assertRaises(ValueError):
            self.register()
        self.assertFalse(self.inventory._exists())

    def test_dossier_revoked_blocks_registration(self):
        self.prepare()
        self.state('tech_hatch',status='unavailable')
        with self.assertRaises(ValueError):
            self.register()

    def test_world_isolation(self):
        self.prepare()
        self.register()
        other=create_scenario(self.store,'other')
        self.assertEqual(EmbryoInventory(CommandGateway(self.store,other))
                         .status()['record_count'],0)

    def test_event_provenance(self):
        self.prepare()
        self.register()
        self.move('incubating')
        events=self.store.get_events(self.wid)
        relevant=[e for e in events if e['event_type'].startswith('embryo_specimen')]
        self.assertEqual(len(relevant),2)
        self.assertTrue(all(e['payload']['self_reported'] for e in relevant))
        self.assertTrue(all(e['payload']['living_dinosaurs_created']==0
                            for e in relevant))

    def test_readonly_status_after_registration(self):
        self.prepare()
        self.register()
        old=self.g.m.conn.total_changes
        self.inventory.status()
        self.inventory.status('batch1')
        self.assertEqual(old,self.g.m.conn.total_changes)

    def test_executive_permission_required(self):
        self.prepare()
        self.state('player',alive=False)
        with self.assertRaises(ValueError):
            self.register()

    def test_sqlite_persistence(self):
        with tempfile.TemporaryDirectory() as td:
            path=str(Path(td)/'world.db')
            st=WorldStore(path)
            try:
                wid=create_scenario(st,'persist')
                g=CommandGateway(st,wid)
                g.m.hire('wu',0,'employee')
                st.add_entity(wid,'nublar_lab','facility','Lab',
                    definition={'location_id':'nublar','park_role':'lab'},
                    state={'status':'active'})
                for stage,tid in STAGES:
                    _,es=g.m.snapshot()
                    tech=es[tid]
                    tech['state']['status']='available'
                    with g.m.transaction():
                        g.m.save(tech)
                    DinoResearch(g).record('velociraptor',stage,'wu','Review '+stage)
                b=EmbryoBatches(g)
                b.create('batch1','velociraptor','nublar','nublar_lab',
                         'wu',1,'Plan')
                b.decide('batch1','approve')
                i=EmbryoInventory(g)
                i.register('e1','batch1','wu','Evidence')
                i.transition('e1','incubating','wu','Checked')
            finally:
                st.close()
            st=WorldStore(path)
            try:
                status=EmbryoInventory(CommandGateway(st,wid)).status()
                self.assertEqual(status['record_count'],1)
                self.assertEqual(status['specimens'][0]['state'],'incubating')
            finally:
                st.close()
