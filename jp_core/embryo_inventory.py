"""08-06: human-attested embryo specimen registry and incubation checks.

A specimen is registered from a documentary approved batch with named
employee evidence. These are simulated/attested records, not generated life.
No live dinosaur, automatic hatching, breeding, population change or safety
approval can be inferred from an embryo registry row.
"""
from .embryo_batches import EmbryoBatches
from .dino_research import DinoResearch
from .park_operations import SITE_IDS

STATES=('registered','incubating','viability_review','nonviable')
TRANSITIONS={
    'registered':('incubating','nonviable'),
    'incubating':('viability_review','nonviable'),
    'viability_review':('nonviable',),
    'nonviable':(),
}


class EmbryoInventory:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='embryo_specimen_records'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS embryo_specimen_records(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            embryo_id TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            species_id TEXT NOT NULL,
            site_id TEXT NOT NULL,
            facility_id TEXT NOT NULL,
            responsible_id TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN
                ('registered','incubating','viability_review','nonviable')),
            recorded_date TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            evidence TEXT NOT NULL,
            PRIMARY KEY(world_id,embryo_id)
        )""")

    def _rows(self):
        if not self._exists():
            return []
        return [dict(x) for x in self.m.conn.execute("""SELECT *
            FROM embryo_specimen_records WHERE world_id=? ORDER BY embryo_id""",
            (self.m.world_id,))]

    @staticmethod
    def _text(value,label,maxlen=80):
        if type(value) is not str or not value or len(value)>maxlen:
            raise ValueError(label+'の指定が不正です。')

    def _validate_facility(self,entities,site_id,facility_id):
        if site_id not in SITE_IDS:
            raise ValueError('不正な島です。')
        facility=entities.get(facility_id)
        if (not facility or facility['entity_type']!='facility'
            or facility['definition'].get('location_id')!=site_id
            or facility['definition'].get('park_role')!='lab'
            or facility['state'].get('status')!='active'):
            raise ValueError('稼働中の島内研究施設が必要です。')

    def register(self,embryo_id,batch_id,responsible_id,evidence):
        for key,val in (('胚識別ID',embryo_id),('バッチID',batch_id),
                        ('担当者',responsible_id)):
            self._text(val,key)
        self._text(evidence,'根拠',500)
        if not evidence.strip():
            raise ValueError('空白の根拠は不可です。')
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,responsible_id)
            batch=next((x for x in EmbryoBatches(self.g)._rows()
                        if x['batch_id']==batch_id),None)
            if batch is None or batch['status']!='approved':
                raise ValueError('承認済み胚バッチ計画が必要です。')
            self._validate_facility(entities,batch['site_id'],batch['facility_id'])
            if not DinoResearch(self.g).species(
                    batch['species_id'])['pre_hatching_dossier_complete']:
                raise ValueError('種別研究書類が現在有効ではありません。')
            specimens=self._rows()
            if any(x['embryo_id']==embryo_id for x in specimens):
                raise ValueError('胚識別IDは世界線内で一意です。')
            if sum(x['batch_id']==batch_id for x in specimens)>=batch['quantity']:
                raise ValueError('承認計画の数量上限を超えています。')
            self._tables()
            self.m.conn.execute("""INSERT INTO embryo_specimen_records(
                world_id,embryo_id,batch_id,species_id,site_id,facility_id,
                responsible_id,state,recorded_date,updated_date,evidence)
                VALUES(?,?,?,?,?,?,?,'registered',?,?,?)""",
                (self.m.world_id,embryo_id,batch_id,batch['species_id'],
                 batch['site_id'],batch['facility_id'],responsible_id,day,
                 day,evidence.strip()))
            self.m.event(day,'embryo_specimen_attested',{
                'embryo_id':embryo_id,'batch_id':batch_id,
                'species_id':batch['species_id'],'responsible_id':responsible_id,
                'evidence':evidence.strip(),'self_reported':True,
                'living_dinosaurs_created':0,'hatching_performed':False,
                'action_executed':False,'api_calls':0})
            return {'status':'registered','embryo_id':embryo_id,
                    'self_reported':True,'hatching_performed':False,
                    'action_executed':False}

    def transition(self,embryo_id,target,responsible_id,evidence):
        self._text(embryo_id,'胚識別ID')
        self._text(responsible_id,'担当者')
        self._text(evidence,'根拠',500)
        if not evidence.strip():
            raise ValueError('空白の根拠は不可です。')
        if type(target) is not str or target not in STATES:
            raise ValueError('不正な遷移先です。')
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,responsible_id)
            old=next((x for x in self._rows()
                      if x['embryo_id']==embryo_id),None)
            if old is None:
                raise ValueError('胚記録が存在しません。')
            # 08-07: a hatched embryo remains as provenance in the old
            # incubation ledger, but cannot be reused or altered.
            has_hatches=self.m.conn.execute("""SELECT 1 FROM sqlite_master
                WHERE type='table' AND name='dinosaur_hatch_records'""").fetchone()
            if has_hatches and self.m.conn.execute("""SELECT 1 FROM
                dinosaur_hatch_records WHERE world_id=? AND embryo_id=?""",
                (self.m.world_id,embryo_id)).fetchone():
                raise ValueError('孵化記録済みの胚は再遷移できません。')
            if target==old['state']:
                return {'status':'unchanged','embryo_id':embryo_id,
                        'action_executed':False}
            if target not in TRANSITIONS[old['state']]:
                raise ValueError('この状態遷移は許可されていません。')
            if target!='nonviable':
                self._validate_facility(entities,old['site_id'],old['facility_id'])
            self.m.conn.execute("""UPDATE embryo_specimen_records
                SET state=?,responsible_id=?,updated_date=?,evidence=?
                WHERE world_id=? AND embryo_id=?""",
                (target,responsible_id,day,evidence.strip(),
                 self.m.world_id,embryo_id))
            self.m.event(day,'embryo_specimen_state_attested',{
                'embryo_id':embryo_id,'previous_state':old['state'],
                'state':target,'responsible_id':responsible_id,
                'evidence':evidence.strip(),'self_reported':True,
                'living_dinosaurs_created':0,'hatching_performed':False,
                'action_executed':False,'api_calls':0})
            return {'status':target,'embryo_id':embryo_id,
                    'self_reported':True,'hatching_performed':False,
                    'action_executed':False}

    def status(self,batch_id=None):
        self.g.context()
        if batch_id is not None:
            self._text(batch_id,'バッチID')
        rows=self._rows()
        if batch_id is not None:
            rows=[x for x in rows if x['batch_id']==batch_id]
        return {'date':self.g.context()['date'],'specimens':rows,
                'record_count':len(rows),
                'nonviable_count':sum(x['state']=='nonviable' for x in rows),
                'actual_biological_viability_verified':False,
                'living_dinosaurs_created':0,'hatching_authorized':False,
                'animal_population_modified':False,
                'interpretation':'human_attested_simulation_records_not_real_life',
                'action_executed':False,'api_calls':0,'read_only':True}
