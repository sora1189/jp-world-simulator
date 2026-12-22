"""08-04: source-grounded documentary species research gates, no animals."""
import tempfile
import unittest
from pathlib import Path

from jp_core.world import WorldStore
from jp_core.scenario import create_scenario
from jp_core.commands import CommandGateway
from jp_core.dino_research import DinoResearch, STAGES, STAGE_KEYS


class DinoResearchTests(unittest.TestCase):
    def setUp(self):
        self.store=WorldStore(':memory:')
        self.addCleanup(self.store.close)
        self.world=create_scenario(self.store,'species')
        self.g=CommandGateway(self.store,self.world)
        self.d=DinoResearch(self.g)

    def change(self,entity_id,**values):
        with self.g.m.transaction():
            _,es=self.g.m.snapshot()
            e=es[entity_id]
            e['state'].update(values)
            self.g.m.save(e)

    def ready(self,*stages):
        for stage in stages:
            technology=dict(STAGES)[stage]
            self.change(technology,status='available')

    def researcher(self):
        self.g.m.hire('wu',0,'dna-scientist-hired')

    def review(self,stage,scientist='wu'):
        return self.d.record('velociraptor',stage,scientist,'Research ledger evidence')

    def milestone(self,stage):
        return next(x for x in self.d.species('velociraptor')['milestones']
                    if x['stage']==stage)

    def test_initial_unavailable_and_zero_population(self):
        item=self.d.species('velociraptor')
        self.assertEqual(len(item['milestones']),6)
        self.assertEqual(item['population'],0)
        self.assertFalse(item['pre_hatching_dossier_complete'])
        self.assertFalse(item['hatching_authorized'])

    def test_overview_contains_canonical_scenario_species(self):
        ids=[x['species_id'] for x in self.d.overview()['species']]
        self.assertIn('velociraptor',ids)
        self.assertIn('tyrannosaurus',ids)
        self.assertGreaterEqual(len(ids),10)

    def test_read_only_no_schema_changes(self):
        before=self.g.m.conn.total_changes
        self.d.overview()
        self.d.species('velociraptor')
        self.assertEqual(self.g.m.conn.total_changes,before)
        self.assertFalse(self.d._exists())

    def test_unknown_species_rejected(self):
        for value in ('unknown','',None,True,11):
            with self.assertRaises(ValueError):
                self.d.species(value)

    def test_no_research_no_review(self):
        self.researcher()
        with self.assertRaises(ValueError):
            self.review('specimen')
        self.assertFalse(self.d._exists())

    def test_general_technology_allows_first_stage(self):
        self.researcher()
        self.ready('specimen')
        result=self.review('specimen')
        self.assertEqual(result['status'],'recorded')
        self.assertTrue(self.milestone('specimen')['review_current'])
        self.assertFalse(self.milestone('ancient_dna')['review_current'])

    def test_general_research_is_not_species_specific_evidence(self):
        self.ready('specimen')
        self.assertTrue(self.milestone('specimen')['technology_available'])
        self.assertFalse(self.milestone('specimen')['review_current'])

    def test_later_stage_requires_predecessor(self):
        self.researcher()
        self.ready('specimen','ancient_dna')
        with self.assertRaises(ValueError):
            self.review('ancient_dna')
        self.review('specimen')
        self.assertEqual(self.review('ancient_dna')['status'],'recorded')

    def test_all_stages_requires_human_declarations(self):
        self.researcher()
        self.ready(*STAGE_KEYS)
        for stage in STAGE_KEYS:
            self.assertEqual(self.review(stage)['status'],'recorded')
        report=self.d.species('velociraptor')
        self.assertTrue(report['pre_hatching_dossier_complete'])
        self.assertFalse(report['hatching_authorized'])
        self.assertFalse(report['living_animal_created'])
        self.assertFalse(report['embryo_created'])
        self.assertFalse(report['biological_viability_verified'])

    def test_all_stages_never_change_population(self):
        self.researcher()
        self.ready(*STAGE_KEYS)
        before=self.g.m.snapshot()[1]['velociraptor']['state'].copy()
        for stage in STAGE_KEYS:
            self.review(stage)
        self.assertEqual(self.g.m.snapshot()[1]['velociraptor']['state'],before)
        self.assertEqual(self.g.m.snapshot()[1]['ingen']['state']['dinosaur_count'],0)

    def test_review_does_not_auto_complete_general_projects(self):
        self.researcher()
        self.ready('specimen')
        before=self.g.m.snapshot()[1]['research_specimen']['state'].copy()
        self.review('specimen')
        self.assertEqual(self.g.m.snapshot()[1]['research_specimen']['state'],before)

    def test_unknown_human_rejected(self):
        self.ready('specimen')
        for person in ('wu','player','nobody','',None):
            with self.assertRaises(ValueError):
                self.d.record('velociraptor','specimen',person,'Sample batch')

    def test_invalid_evidence_rejected(self):
        self.ready('specimen')
        self.researcher()
        for ev in ('','  ',None,42,'x'*501):
            with self.assertRaises(ValueError):
                self.d.record('velociraptor','specimen','wu',ev)

    def test_invalid_stage_rejected(self):
        self.ready('specimen')
        self.researcher()
        for value in ('hatch','',None,True,0):
            with self.assertRaises(ValueError):
                self.d.record('velociraptor',value,'wu','Evidence')

    def test_idempotent_same_review(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.assertEqual(self.review('specimen')['status'],'unchanged')
        events=[e for e in self.store.get_events(self.world)
                if e['event_type']=='dino_research_review_declared']
        self.assertEqual(len(events),1)

    def test_review_evidence_update_audited(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.d.record('velociraptor','specimen','wu','A second notebook entry')
        self.assertEqual(self.milestone('specimen')['evidence'],
                         'A second notebook entry')
        self.assertEqual(len([e for e in self.store.get_events(self.world)
                              if e['event_type']=='dino_research_review_declared']),2)

    def test_employee_termination_invalidates_old_review(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.change('wu',employment='inactive')
        self.assertFalse(self.milestone('specimen')['review_current'])

    def test_deceased_scientist_invalidates_review(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.change('wu',alive=False)
        self.assertFalse(self.milestone('specimen')['review_current'])

    def test_technology_unavailable_invalidates_old_review(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.change('tech_specimen',status='unavailable')
        self.assertFalse(self.milestone('specimen')['review_current'])

    def test_invalid_predecessor_invalidates_downstream(self):
        self.ready('specimen','ancient_dna')
        self.researcher()
        self.review('specimen')
        self.review('ancient_dna')
        self.change('tech_specimen',status='unavailable')
        self.assertFalse(self.milestone('ancient_dna')['review_current'])

    def test_recorded_cannot_override_with_unavailable_technology(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.change('tech_specimen',status='unavailable')
        with self.assertRaises(ValueError):
            self.d.record('velociraptor','specimen','wu','New evidence')

    def test_evidence_world_isolation(self):
        second=create_scenario(self.store,'alternate')
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        other=DinoResearch(CommandGateway(self.store,second))
        self.assertFalse(other.species('velociraptor')
                         ['milestones'][0]['review_recorded'])

    def test_species_isolation_same_world(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        self.assertFalse(self.d.species('tyrannosaurus')
                         ['milestones'][0]['review_recorded'])

    def test_save_reopen_persists_documentary_review(self):
        with tempfile.TemporaryDirectory() as td:
            db=str(Path(td)/'world.sqlite')
            st=WorldStore(db)
            try:
                world=create_scenario(st,'persists')
                g=CommandGateway(st,world)
                g.m.hire('wu',0,'researcher-joined')
                _,es=g.m.snapshot()
                tech=es['tech_specimen']
                tech['state']['status']='available'
                with g.m.transaction():
                    g.m.save(tech)
                DinoResearch(g).record('velociraptor','specimen','wu',
                                       'Sample register 1')
            finally:
                st.close()
            st=WorldStore(db)
            try:
                d=DinoResearch(CommandGateway(st,world))
                first=d.species('velociraptor')['milestones'][0]
                self.assertTrue(first['review_current'])
                self.assertEqual(first['evidence'],'Sample register 1')
            finally:
                st.close()

    def test_cannot_write_without_executive_authority(self):
        self.ready('specimen')
        self.researcher()
        self.change('player',alive=False)
        with self.assertRaises(ValueError):
            self.review('specimen')
        self.assertFalse(self.d._exists())

    def test_event_contains_documentary_not_biological_provenance(self):
        self.ready('specimen')
        self.researcher()
        self.review('specimen')
        event=[e for e in self.store.get_events(self.world)
               if e['event_type']=='dino_research_review_declared'][0]
        self.assertTrue(event['payload']['self_reported'])
        self.assertEqual(event['payload']['organisms_created'],0)
        self.assertEqual(event['payload']['embryos_created'],0)
        self.assertFalse(event['payload']['research_progress_modified'])
