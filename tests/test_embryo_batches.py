"""08-05 embryo batch planning/approval; no biological state changes."""
import tempfile
import unittest
from pathlib import Path
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch, STAGES
from jp_core.embryo_batches import EmbryoBatches


class EmbryoBatchTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.wid=create_scenario(self.store,'embryo-test')
        self.g=CommandGateway(self.store,self.wid)
        self.b=EmbryoBatches(self.g)

    def modify(self,eid,**state):
        with self.g.m.transaction():
            _,entities=self.g.m.snapshot()
            item=entities[eid]
            item['state'].update(state)
            self.g.m.save(item)

    def prepare(self):
        self.g.m.hire('wu',0,'embryo-researcher-hired')
        self.store.add_entity(self.wid,'nublar_lab','facility','Nublar Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        for stage,tid in STAGES:
            self.modify(tid,status='available')
            DinoResearch(self.g).record('velociraptor',stage,'wu',
                                         'Document review '+stage)

    def draft(self,bid='batch-001',quantity=5):
        return self.b.create(bid,'velociraptor','nublar','nublar_lab',
                             'wu',quantity,'Lab preparation planning')

    def events(self,kind):
        return [e for e in self.store.get_events(self.wid)
                if e['event_type']==kind]

    def test_initial_empty_read_only_no_table(self):
        before=self.g.m.conn.total_changes
        self.assertEqual(self.b.status()['batches'],[])
        self.assertFalse(self.b._exists())
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_no_dossier_no_draft(self):
        self.g.m.hire('wu',0,'embryo-researcher-hired')
        self.store.add_entity(self.wid,'nublar_lab','facility','Nublar Lab',
            definition={'location_id':'nublar','park_role':'lab'},
            state={'status':'active'})
        with self.assertRaises(ValueError):
            self.draft()
        self.assertFalse(self.b._exists())

    def test_dossier_but_no_lab_rejected(self):
        self.prepare()
        self.modify('nublar_lab',status='building')
        with self.assertRaises(ValueError):
            self.draft()

    def test_research_lab_must_be_on_requested_island(self):
        self.prepare()
        with self.assertRaises(ValueError):
            self.b.create('bad','velociraptor','sorna','nublar_lab',
                          'wu',5,'Research')

    def test_draft_creates_only_planning_data(self):
        self.prepare()
        before=self.g.m.snapshot()
        result=self.draft()
        self.assertEqual(result['status'],'draft')
        self.assertEqual(before,self.g.m.snapshot())
        self.assertEqual(self.b.status()['total_planned_units'],0)
        self.assertEqual(self.b.status()['batches'][0]['quantity'],5)

    def test_approval_is_explicit_and_not_biological(self):
        self.prepare()
        self.draft()
        result=self.b.decide('batch-001','approve')
        self.assertEqual(result['status'],'approved')
        report=self.b.status()
        self.assertEqual(report['total_planned_units'],5)
        self.assertEqual(report['physical_embryos_verified'],0)
        self.assertEqual(report['living_dinosaurs_created'],0)
        self.assertEqual(self.g.m.snapshot()[1]['velociraptor']['state']['population'],0)

    def test_cancel_draft_does_not_add_planned_units(self):
        self.prepare()
        self.draft()
        self.assertEqual(self.b.decide('batch-001','cancel')['status'],
                         'cancelled')
        self.assertEqual(self.b.status()['total_planned_units'],0)

    def test_approve_same_decision_idempotent(self):
        self.prepare()
        self.draft()
        self.b.decide('batch-001','approve')
        self.assertEqual(self.b.decide('batch-001','approve')['status'],
                         'unchanged')
        self.assertEqual(len(self.events('embryo_batch_plan_decided')),1)

    def test_cannot_cancel_approved_plan(self):
        self.prepare()
        self.draft()
        self.b.decide('batch-001','approve')
        with self.assertRaises(ValueError):
            self.b.decide('batch-001','cancel')

    def test_cannot_approve_cancelled_plan(self):
        self.prepare()
        self.draft()
        self.b.decide('batch-001','cancel')
        with self.assertRaises(ValueError):
            self.b.decide('batch-001','approve')

    def test_duplicate_batch_id_rejected(self):
        self.prepare()
        self.draft()
        with self.assertRaises(ValueError):
            self.draft()

    def test_approval_rechecks_dossier(self):
        self.prepare()
        self.draft()
        self.modify('tech_hatch',status='unavailable')
        with self.assertRaises(ValueError):
            self.b.decide('batch-001','approve')
        self.assertEqual(self.b.status()['batches'][0]['status'],'draft')

    def test_approval_rechecks_scientist(self):
        self.prepare()
        self.draft()
        self.modify('wu',employment='inactive')
        with self.assertRaises(ValueError):
            self.b.decide('batch-001','approve')

    def test_approval_rechecks_facility(self):
        self.prepare()
        self.draft()
        self.modify('nublar_lab',status='not_built')
        with self.assertRaises(ValueError):
            self.b.decide('batch-001','approve')

    def test_cancel_remains_available_when_requirements_lapse(self):
        self.prepare()
        self.draft()
        self.modify('wu',employment='inactive')
        self.assertEqual(self.b.decide('batch-001','cancel')['status'],
                         'cancelled')

    def test_unknown_species_or_bad_site_rejected(self):
        self.prepare()
        with self.assertRaises(ValueError):
            self.b.create('x','unknown','nublar','nublar_lab','wu',1,'Lab')
        with self.assertRaises(ValueError):
            self.b.create('x','velociraptor','research_base','nublar_lab',
                          'wu',1,'Lab')

    def test_bad_quantity_rejected(self):
        self.prepare()
        for value in (0,-1,1001,True,'2',None):
            with self.assertRaises(ValueError):
                self.b.create('x','velociraptor','nublar','nublar_lab',
                              'wu',value,'Lab')

    def test_purpose_required_and_bounded(self):
        self.prepare()
        for value in ('','  ',None,7,'x'*501):
            with self.assertRaises(ValueError):
                self.b.create('x','velociraptor','nublar','nublar_lab',
                              'wu',1,value)

    def test_invalid_batch_id_rejected(self):
        self.prepare()
        for value in ('',True,None,'z'*81):
            with self.assertRaises(ValueError):
                self.b.create(value,'velociraptor','nublar',
                              'nublar_lab','wu',1,'Lab')

    def test_invalid_decision_rejected(self):
        self.prepare()
        self.draft()
        for value in ('archive','',True,None):
            with self.assertRaises(ValueError):
                self.b.decide('batch-001',value)

    def test_multiple_batches_count_approved_only(self):
        self.prepare()
        self.draft('first',3)
        self.draft('second',7)
        self.b.decide('first','approve')
        self.assertEqual(self.b.status()['total_planned_units'],3)
        self.b.decide('second','approve')
        self.assertEqual(self.b.status()['total_planned_units'],10)

    def test_world_isolation(self):
        self.prepare()
        self.draft()
        other=create_scenario(self.store,'independent')
        self.assertEqual(EmbryoBatches(CommandGateway(self.store,other))
                         .status()['batches'],[])

    def test_record_events_no_physical_creation(self):
        self.prepare()
        self.draft()
        self.b.decide('batch-001','approve')
        self.assertEqual(self.events('embryo_batch_plan_created')[0]
                         ['payload']['embryos_created'],0)
        self.assertEqual(self.events('embryo_batch_plan_decided')[0]
                         ['payload']['animals_created'],0)

    def test_executive_authorization_required(self):
        self.prepare()
        self.modify('player',alive=False)
        with self.assertRaises(ValueError):
            self.draft()
        self.assertFalse(self.b._exists())

    def test_status_filter_and_no_mutations(self):
        self.prepare()
        self.draft('first',1)
        self.draft('second',2)
        before=self.g.m.conn.total_changes
        self.assertEqual(len(self.b.status('first')['batches']),1)
        self.assertEqual(len(self.b.status('missing')['batches']),0)
        self.assertEqual(before,self.g.m.conn.total_changes)

    def test_sqlite_restart_preserves_approved_plan(self):
        with tempfile.TemporaryDirectory() as td:
            db=str(Path(td)/'world.sqlite')
            st=WorldStore(db)
            try:
                world=create_scenario(st,'db-restart')
                g=CommandGateway(st,world)
                g.m.hire('wu',0,'researcher')
                st.add_entity(world,'nublar_lab','facility','Nublar Lab',
                     definition={'location_id':'nublar','park_role':'lab'},
                     state={'status':'active'})
                for stage,tid in STAGES:
                    _,es=g.m.snapshot()
                    tech=es[tid]
                    tech['state']['status']='available'
                    with g.m.transaction():
                        g.m.save(tech)
                    DinoResearch(g).record('velociraptor',stage,'wu',
                                           'Ledger '+stage)
                batches=EmbryoBatches(g)
                batches.create('batch','velociraptor','nublar',
                               'nublar_lab','wu',2,'Plan')
                batches.decide('batch','approve')
            finally:
                st.close()
            st=WorldStore(db)
            try:
                rows=EmbryoBatches(CommandGateway(st,world)).status()['batches']
                self.assertEqual(rows[0]['status'],'approved')
                self.assertEqual(rows[0]['quantity'],2)
            finally:
                st.close()
