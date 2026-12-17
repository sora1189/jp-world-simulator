"""Phase 08-05: authorized embryo batch *planning* ledger.

No batch is a physical embryo or living dinosaur. All creation/approval/
cancellation is human-confirmed, world-scoped, audit-tracked and does not
change species populations, research, funds, or facility state.
"""
from .dino_research import DinoResearch
from .park_operations import SITE_IDS

MAX_QUANTITY=1000


class EmbryoBatches:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='embryo_batch_plans'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS embryo_batch_plans (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            batch_id TEXT NOT NULL,
            species_id TEXT NOT NULL,
            site_id TEXT NOT NULL,
            facility_id TEXT NOT NULL,
            scientist_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 1000),
            status TEXT NOT NULL CHECK(status IN ('draft','approved','cancelled')),
            created_date TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            purpose TEXT NOT NULL,
            PRIMARY KEY(world_id,batch_id)
        )""")

    @staticmethod
    def _identifier(value,label):
        if type(value) is not str or not value or len(value)>80:
            raise ValueError(label+'は1～80文字で指定してください。')

    @staticmethod
    def _validate_quantity(quantity):
        if type(quantity) is not int or not 1<=quantity<=MAX_QUANTITY:
            raise ValueError('計画数量は1～1000の整数です。')

    def _rows(self):
        if not self._exists():
            return []
        return [dict(row) for row in self.m.conn.execute("""SELECT *
            FROM embryo_batch_plans WHERE world_id=? ORDER BY
            batch_id""",(self.m.world_id,))]

    def _requirements(self,species_id,site_id,facility_id,scientist_id):
        _,entities=self.m.snapshot()
        if type(site_id) is not str or site_id not in SITE_IDS:
            raise ValueError('研究島はnublarまたはsornaで指定してください。')
        DinoResearch._species(entities,species_id)
        DinoResearch._scientist(entities,scientist_id)
        facility=entities.get(facility_id)
        if (not facility or facility['entity_type']!='facility'
            or facility['definition'].get('location_id')!=site_id):
            raise ValueError('島内の指定された研究施設が見つかりません。')
        if facility['definition'].get('park_role')!='lab':
            raise ValueError('研究施設として定義された設備が必要です。')
        if facility['state'].get('status')!='active':
            raise ValueError('研究施設が稼働していません。')
        research=DinoResearch(self.g).species(species_id)
        if not research['pre_hatching_dossier_complete']:
            raise ValueError('この種の孵化準備までの書類確認が未完了です。')
        return research

    def create(self,batch_id,species_id,site_id,facility_id,
               scientist_id,quantity,purpose):
        self._identifier(batch_id,'計画ID')
        self._identifier(species_id,'種ID')
        self._identifier(facility_id,'施設ID')
        self._identifier(scientist_id,'研究者ID')
        self._validate_quantity(quantity)
        if type(purpose) is not str or not purpose.strip() or len(purpose)>500:
            raise ValueError('計画の目的を1～500文字で記録してください。')
        with self.m.transaction():
            day=self.g.context()['date']
            if any(r['batch_id']==batch_id for r in self._rows()):
                raise ValueError('同じ世界に計画IDが存在します。')
            self._requirements(species_id,site_id,facility_id,scientist_id)
            self._tables()
            self.m.conn.execute("""INSERT INTO embryo_batch_plans (
                world_id,batch_id,species_id,site_id,facility_id,scientist_id,
                quantity,status,created_date,updated_date,purpose)
                VALUES(?,?,?,?,?, ?,?,'draft',?,?,?)""",
                (self.m.world_id,batch_id,species_id,site_id,facility_id,
                 scientist_id,quantity,day,day,purpose.strip()))
            self.m.event(day,'embryo_batch_plan_created',{
                'batch_id':batch_id,'species_id':species_id,'site_id':site_id,
                'facility_id':facility_id,'scientist_id':scientist_id,
                'quantity':quantity,'planning_only':True,
                'embryos_created':0,'animals_created':0,
                'action_executed':False,'api_calls':0})
            return {'status':'draft','batch_id':batch_id,
                    'planning_only':True,'embryos_created':0,
                    'animals_created':0,'action_executed':False}

    def decide(self,batch_id,decision):
        self._identifier(batch_id,'計画ID')
        if type(decision) is not str or decision not in ('approve','cancel'):
            raise ValueError('操作はapproveまたはcancelです。')
        with self.m.transaction():
            day=self.g.context()['date']
            row=next((r for r in self._rows() if r['batch_id']==batch_id),None)
            if not row:
                raise ValueError('対象計画が存在しません。')
            destination={'approve':'approved','cancel':'cancelled'}[decision]
            if row['status']==destination:
                return {'status':'unchanged','batch_id':batch_id,
                        'action_executed':False}
            if row['status']!='draft':
                raise ValueError('確定後の変更または取消はできません。')
            if decision=='approve':
                self._requirements(row['species_id'],row['site_id'],
                                   row['facility_id'],row['scientist_id'])
            self.m.conn.execute("""UPDATE embryo_batch_plans
                SET status=?,updated_date=? WHERE world_id=? AND batch_id=?""",
                (destination,day,self.m.world_id,batch_id))
            self.m.event(day,'embryo_batch_plan_decided',{
                'batch_id':batch_id,'decision':decision,
                'planning_only':True,'embryos_created':0,'animals_created':0,
                'action_executed':False,'api_calls':0})
            return {'status':destination,'batch_id':batch_id,
                    'planning_only':True,'embryos_created':0,'animals_created':0,
                    'action_executed':False}

    def status(self,batch_id=None):
        self.g.context()
        if batch_id is not None:
            self._identifier(batch_id,'計画ID')
        rows=self._rows()
        if batch_id is not None:
            rows=[r for r in rows if r['batch_id']==batch_id]
        return {'date':self.g.context()['date'],'batches':rows,
                'total_planned_units':sum(r['quantity'] for r in rows
                      if r['status']=='approved'),
                'physical_embryos_verified':0,
                'living_dinosaurs_created':0,'action_executed':False,
                'read_only':True,'api_calls':0}
