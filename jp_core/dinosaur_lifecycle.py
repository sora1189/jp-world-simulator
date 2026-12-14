"""Phase 08-07: explicitly attested hatching and individual dinosaur ledger.

This is a deterministic game-state *attestation*, not biological simulation.
No automatic hatch, unsafe enclosure transfer, population creation without
explicit player approval, AI request, money movement, or invented accidents.
Each new animal remains in the source research facility's quarantine registry;
release into a paddock needs a future, separately authorized subsystem.
"""
import json
from .dinosaur_biology import initial_state
from .reproduction import founder, visible, public_state
from .dino_research import DinoResearch
from .embryo_batches import EmbryoBatches
from .embryo_inventory import EmbryoInventory

HEALTH=('unknown','stable','needs_care','critical','deceased')


class DinosaurLifecycle:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    @staticmethod
    def _id(value,label):
        if type(value) is not str or not value or len(value)>80:
            raise ValueError(label+'は1～80文字で指定してください。')

    @staticmethod
    def _evidence(value):
        if type(value) is not str or not value.strip() or len(value)>500:
            raise ValueError('具体的な申告根拠が必要です。')
        return value.strip()

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='dinosaur_hatch_records'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS dinosaur_hatch_records (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            embryo_id TEXT NOT NULL,
            dinosaur_id TEXT NOT NULL,
            species_id TEXT NOT NULL,
            batch_id TEXT NOT NULL,
            scientist_id TEXT NOT NULL,
            evidence TEXT NOT NULL,
            hatched_date TEXT NOT NULL,
            PRIMARY KEY(world_id,embryo_id),
            UNIQUE(world_id,dinosaur_id)
        )""")

    def _hatches(self):
        if not self._exists():
            return []
        return [dict(r) for r in self.m.conn.execute("""SELECT *
            FROM dinosaur_hatch_records WHERE world_id=?
            ORDER BY dinosaur_id""",(self.m.world_id,))]

    def hatch(self,embryo_id,dinosaur_id,scientist_id,evidence):
        for name,value in (('胚ID',embryo_id),('恐竜ID',dinosaur_id),
                           ('担当研究者ID',scientist_id)):
            self._id(value,name)
        evidence=self._evidence(evidence)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,scientist_id)
            embryo=next((e for e in EmbryoInventory(self.g)._rows()
                         if e['embryo_id']==embryo_id),None)
            if embryo is None or embryo['state']!='viability_review':
                raise ValueError('生存可能性レビュー待ちの胚記録が必要です。')
            if any(x['embryo_id']==embryo_id for x in self._hatches()):
                raise ValueError('この胚は既に孵化記録に使用されています。')
            if dinosaur_id in entities:
                raise ValueError('恐竜個体IDは世界内の既存Entityと重複できません。')
            if any(x['dinosaur_id']==dinosaur_id for x in self._hatches()):
                raise ValueError('恐竜個体IDが既に使用されています。')
            batch=next((b for b in EmbryoBatches(self.g)._rows()
                        if b['batch_id']==embryo['batch_id']),None)
            if batch is None or batch['status']!='approved':
                raise ValueError('胚バッチが現在承認済みである必要があります。')
            if (batch['species_id']!=embryo['species_id']
                or batch['site_id']!=embryo['site_id']
                or batch['facility_id']!=embryo['facility_id']):
                raise ValueError('胚と承認済みバッチの情報が一致しません。')
            EmbryoInventory(self.g)._validate_facility(
                entities,embryo['site_id'],embryo['facility_id'])
            if not DinoResearch(self.g).species(
                    embryo['species_id'])['pre_hatching_dossier_complete']:
                raise ValueError('種別研究レビューが失効しています。')
            species=entities.get(embryo['species_id'])
            company=entities['ingen']
            if (type(species['state'].get('population')) is not int
                or species['state']['population']<0
                or type(company['state'].get('dinosaur_count')) is not int
                or company['state']['dinosaur_count']<0):
                raise ValueError('既存の個体数台帳が不正です。')
            # Atomic low-level insert: WorldStore.add_entity commits itself;
            # never call it within this world transaction.
            definition={'species_id':embryo['species_id'],
                        'origin_embryo_id':embryo_id,
                        'batch_id':embryo['batch_id'],
                        'source':'08-07 executive attestation',
                        'status':'game_original_provisional'}
            state={'alive':True,'health':'unknown',
                   'life_stage':'hatchling',
                   'location_id':embryo['facility_id'],
                   'site_id':embryo['site_id'],
                   'housing':'lab_quarantine',
                   'enclosure_placement_authorized':False,
                   'welfare_verified':False}
            state.update(initial_state(day))
            state.update(founder(dinosaur_id))
            self.m.conn.execute("""INSERT INTO entities(
                world_id,entity_id,entity_type,name,definition_json,
                state_json,provenance,certainty)
                VALUES(?,?, 'dinosaur', ?,?,?, 'game-original','provisional')""",
                (self.m.world_id,dinosaur_id,
                 species['name']+' / '+dinosaur_id,
                 json.dumps(definition,ensure_ascii=False),
                 json.dumps(state,ensure_ascii=False)))
            self._tables()
            self.m.conn.execute("""INSERT INTO dinosaur_hatch_records(
                world_id,embryo_id,dinosaur_id,species_id,batch_id,
                scientist_id,evidence,hatched_date) VALUES(?,?,?,?,?,?,?,?)""",
                (self.m.world_id,embryo_id,dinosaur_id,
                 embryo['species_id'],embryo['batch_id'],
                 scientist_id,evidence,day))
            species['state']['population']+=1
            company['state']['dinosaur_count']+=1
            self.m.save(species)
            self.m.save(company)
            self.m.event(day,'dinosaur_hatch_attested',{
                'embryo_id':embryo_id,'dinosaur_id':dinosaur_id,
                'species_id':embryo['species_id'],
                'batch_id':embryo['batch_id'],'scientist_id':scientist_id,
                'evidence':evidence,'human_attested':True,
                'auto_hatching':False,
                'housing':'lab_quarantine',
                'enclosure_released':False,
                'animal_created_in_game':True,'api_calls':0})
            return {'status':'hatch_recorded','dinosaur_id':dinosaur_id,
                    'species_id':embryo['species_id'],
                    'housing':'lab_quarantine','life_stage':'hatchling',
                    'auto_hatching':False,'enclosure_released':False,
                    'action_executed':True}

    def health(self,dinosaur_id,health,caretaker_id,evidence):
        self._id(dinosaur_id,'恐竜個体ID')
        self._id(caretaker_id,'飼育担当者ID')
        evidence=self._evidence(evidence)
        if type(health) is not str or health not in HEALTH:
            raise ValueError('不正な健康状態です。')
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            DinoResearch._scientist(entities,caretaker_id)
            dinosaur=entities.get(dinosaur_id)
            if not dinosaur or dinosaur['entity_type']!='dinosaur' or not visible(dinosaur):
                raise ValueError('恐竜個体台帳にありません。')
            if dinosaur['state'].get('alive') is not True:
                raise ValueError('死亡した個体は健康状態を変更できません。')
            old=dinosaur['state'].get('health')
            if old==health:
                return {'status':'unchanged','dinosaur_id':dinosaur_id,
                        'action_executed':False}
            dinosaur['state']['health']=health
            if health=='deceased':
                dinosaur['state']['alive']=False
                dinosaur['state']['death_date']=day
                dinosaur['state']['death_cause']='executive_attestation'
                species=entities.get(dinosaur['definition'].get('species_id'))
                company=entities['ingen']
                if (not species or species['entity_type']!='species'
                    or type(species['state'].get('population')) is not int
                    or species['state']['population']<=0
                    or type(company['state'].get('dinosaur_count')) is not int
                    or company['state']['dinosaur_count']<=0):
                    raise ValueError('種別個体数の整合性が不正です。')
                species['state']['population']-=1
                company['state']['dinosaur_count']-=1
                self.m.save(species)
                self.m.save(company)
            self.m.save(dinosaur)
            self.m.event(day,'dinosaur_health_attested',{
                'dinosaur_id':dinosaur_id,
                'previous_health':old,'health':health,
                'caretaker_id':caretaker_id,'evidence':evidence,
                'human_attested':True,'action_executed':True,
                'api_calls':0})
            return {'status':'recorded','dinosaur_id':dinosaur_id,
                    'health':health,'alive':dinosaur['state']['alive'],
                    'action_executed':True}

    def status(self,dinosaur_id=None):
        self.g.context()
        if dinosaur_id is not None:
            self._id(dinosaur_id,'恐竜個体ID')
        _,entities=self.m.snapshot()
        dinosaurs=[{'dinosaur_id':e['entity_id'],
                    'name':e['name'],
                    'species_id':e['definition'].get('species_id'),
                    'origin_embryo_id':e['definition'].get('origin_embryo_id'),
                    'state':public_state(e['state'])}
                   for e in entities.values()
                   if e['entity_type']=='dinosaur' and visible(e)
                   and (dinosaur_id is None or e['entity_id']==dinosaur_id)]
        dinosaurs.sort(key=lambda r:r['dinosaur_id'])
        return {'date':self.g.context()['date'],
                'dinosaurs':dinosaurs,'hatch_records':self._hatches(),
                'living_count':sum(x['state'].get('alive') is True
                                   for x in dinosaurs),
                'automatic_hatching':False,'automatic_enclosure_release':False,
                'external_api_calls':0,'read_only':True}
