"""08-04: specimen-specific evidence dossier and pre-hatching review.

A completed *general* research technology makes a topic eligible for review,
but does not certify a particular species genome or create an animal. All
species-specific marks are explicitly declared by a human executive with a
named qualified scientist and evidence, and are audit-tracked. They do not
advance research projects, consume funds or simulate biology.
"""
from .park_operations import SITE_IDS

STAGES=(
    ('specimen','tech_specimen'),
    ('ancient_dna','tech_ancient_dna'),
    ('sequence','tech_sequence'),
    ('genome','tech_genome'),
    ('embryo','tech_embryo'),
    ('hatch_preparation','tech_hatch'),
)
STAGE_KEYS=tuple(s for s,_ in STAGES)
MAX_EVIDENCE=500


class DinoResearch:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='dino_research_reviews'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dino_research_reviews(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            species_id TEXT NOT NULL,
            stage TEXT NOT NULL,
            scientist_id TEXT NOT NULL,
            evidence TEXT NOT NULL,
            reviewed_date TEXT NOT NULL,
            PRIMARY KEY(world_id,species_id,stage)
        )""")

    def _entries(self):
        if not self._exists():
            return {}
        return {(r['species_id'],r['stage']):dict(r) for r in
                self.m.conn.execute("""SELECT * FROM dino_research_reviews
                    WHERE world_id=? ORDER BY species_id,stage""",
                    (self.m.world_id,))}

    @staticmethod
    def _species(entities,species_id):
        if type(species_id) is not str or not species_id or len(species_id)>80:
            raise ValueError('恐竜の種IDが不正です。')
        species=entities.get(species_id)
        if species is None or species['entity_type']!='species':
            raise ValueError('種が世界に登録されていません。')
        return species

    @staticmethod
    def _scientist(entities,scientist_id):
        if type(scientist_id) is not str or not scientist_id or len(scientist_id)>80:
            raise ValueError('担当研究者IDが不正です。')
        person=entities.get(scientist_id)
        if (not person or person['entity_type']!='person'
            or scientist_id=='player'
            or person['state'].get('employment')!='active'
            or person['state'].get('organization_id')!='ingen'
            or person['state'].get('alive') is not True):
            raise ValueError('現役のInGen社員を研究責任者に指定してください。')
        return person

    def species(self,species_id):
        day=self.g.context()['date']
        _,entities=self.m.snapshot()
        item=self._species(entities,species_id)
        reviews=self._entries()
        milestones=[]
        consecutive=True
        for idx,(stage,tech_id) in enumerate(STAGES):
            tech=entities.get(tech_id)
            tech_ready=bool(tech and tech['entity_type']=='technology'
                            and tech['state'].get('status')=='available')
            review=reviews.get((species_id,stage))
            # Even a previously saved review is no longer usable when the
            # supporting general technology or its named scientist is invalid.
            scientist=entities.get(review['scientist_id']) if review else None
            scientist_valid=bool(scientist and scientist['entity_type']=='person'
                and scientist['state'].get('employment')=='active'
                and scientist['state'].get('organization_id')=='ingen'
                and scientist['state'].get('alive') is True)
            approved=bool(review and scientist_valid and tech_ready and consecutive)
            milestones.append({'stage':stage,'technology_id':tech_id,
                'technology_available':tech_ready,
                'review_recorded':review is not None,
                'review_current':approved,
                'scientist_id':review['scientist_id'] if review else None,
                'evidence':review['evidence'] if review else None,
                'review_date':review['reviewed_date'] if review else None,
                'next_review_eligible':tech_ready and consecutive
                                        and not bool(review),
                'interpretation':'species_specific_documentary_review_only'})
            consecutive=approved
        return {'date':day,'species_id':species_id,'species_name':item['name'],
                'population':item['state'].get('population',0),
                'milestones':milestones,
                'pre_hatching_dossier_complete':consecutive,
                'living_animal_created':False,
                'embryo_created':False,
                'hatching_authorized':False,
                'biological_viability_verified':False,
                'note':'general_research_and_documentary_reviews_are_not_species_genome_or_live_organisms',
                'action_executed':False,'api_calls':0,'read_only':True}

    def overview(self):
        day=self.g.context()['date']
        _,entities=self.m.snapshot()
        species_ids=sorted(e['entity_id'] for e in entities.values()
                           if e['entity_type']=='species')
        return {'date':day,
                'species':[self.species(x) for x in species_ids],
                'action_executed':False,'api_calls':0,'read_only':True}

    def record(self,species_id,stage,scientist_id,evidence):
        if type(stage) is not str or stage not in STAGE_KEYS:
            raise ValueError('研究段階が不正です。')
        if (type(evidence) is not str or not evidence.strip()
            or len(evidence)>MAX_EVIDENCE):
            raise ValueError('具体的な研究確認根拠を指定してください。')
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            self._species(entities,species_id)
            self._scientist(entities,scientist_id)
            current=self.species(species_id)
            target=next(x for x in current['milestones'] if x['stage']==stage)
            if not target['technology_available']:
                raise ValueError('必要な汎用研究技術がまだ完成していません。')
            idx=STAGE_KEYS.index(stage)
            if idx and not current['milestones'][idx-1]['review_current']:
                raise ValueError('前段階の種別確認が未完了または無効です。')
            existing=self._entries().get((species_id,stage))
            detail=evidence.strip()
            if (existing and existing['scientist_id']==scientist_id
                and existing['evidence']==detail):
                return {'status':'unchanged','species_id':species_id,
                        'stage':stage,'action_executed':False}
            self._tables()
            self.m.conn.execute("""INSERT INTO dino_research_reviews
                (world_id,species_id,stage,scientist_id,evidence,reviewed_date)
                VALUES(?,?,?,?,?,?) ON CONFLICT(world_id,species_id,stage)
                DO UPDATE SET scientist_id=excluded.scientist_id,
                evidence=excluded.evidence,
                reviewed_date=excluded.reviewed_date""",
                (self.m.world_id,species_id,stage,scientist_id,detail,day))
            self.m.event(day,'dino_research_review_declared',{
                'species_id':species_id,'stage':stage,
                'technology_id':target['technology_id'],
                'scientist_id':scientist_id,'evidence':detail,
                'self_reported':True,
                'organisms_created':0,'embryos_created':0,
                'research_progress_modified':False,
                'action_executed':False,'api_calls':0})
            return {'status':'recorded','species_id':species_id,
                    'stage':stage,'review_current':True,
                    'self_reported':True,'action_executed':False}
