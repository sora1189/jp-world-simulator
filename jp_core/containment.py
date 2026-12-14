"""08-03: evidence-based, read-only containment and fence readiness.

Inspection records are player-declared checks, NOT verified physical telemetry.
Plans from 08-02 never prove the fence is energized. No dinosaur movement,
incidents, casualties, construction, automatic safety approvals or external AI.
"""
from datetime import date
from .park_operations import CATEGORIES, SITE_IDS
from .power_grid import PowerGrid

CHECKS=('barrier','gate','backup','emergency_access')
VALID_RESULTS=('pass','fail')
MAX_AGE_DAYS=7


class Containment:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='containment_inspections'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS containment_inspections (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            enclosure_id TEXT NOT NULL,
            check_id TEXT NOT NULL,
            result TEXT NOT NULL CHECK(result IN ('pass','fail')),
            inspector_id TEXT NOT NULL,
            game_date TEXT NOT NULL,
            evidence TEXT NOT NULL,
            PRIMARY KEY(world_id,enclosure_id,check_id)
        )""")

    def _enclosure(self,entities,enclosure_id):
        if (type(enclosure_id) is not str or not enclosure_id
            or len(enclosure_id)>80):
            raise ValueError('囲い施設IDが不正です。')
        item=entities.get(enclosure_id)
        if not item or item['entity_type']!='facility':
            raise ValueError('囲い施設が存在しません。')
        category=CATEGORIES.get(enclosure_id,item['definition'].get('park_role'))
        if category!='enclosure' or item['definition'].get('location_id') not in SITE_IDS:
            raise ValueError('島内の囲い施設を指定してください。')
        return item

    def record(self,enclosure_id,check_id,result,inspector_id,evidence):
        """Record an actual *declaration* after direct executive confirmation."""
        if type(check_id) is not str or check_id not in CHECKS:
            raise ValueError('点検項目が不正です。')
        if type(result) is not str or result not in VALID_RESULTS:
            raise ValueError('点検結果は pass / fail です。')
        if (type(inspector_id) is not str or not inspector_id
            or len(inspector_id)>80 or type(evidence) is not str
            or not evidence.strip() or len(evidence)>500):
            raise ValueError('点検担当者と具体的な根拠を指定してください。')
        with self.m.transaction():
            today=self.g.context()['date']
            _,entities=self.m.snapshot()
            enclosure=self._enclosure(entities,enclosure_id)
            inspector=entities.get(inspector_id)
            if (not inspector or inspector['entity_type']!='person'
                or inspector_id=='player'
                or inspector['state'].get('employment')!='active'
                or inspector['state'].get('organization_id')!='ingen'
                or inspector['state'].get('alive') is not True):
                raise ValueError('点検担当者はInGenの現役社員である必要があります。')
            old=None
            if self._exists():
                old=self.m.conn.execute("""SELECT * FROM containment_inspections
                    WHERE world_id=? AND enclosure_id=? AND check_id=?""",
                    (self.m.world_id,enclosure_id,check_id)).fetchone()
            detail=evidence.strip()
            if (old and old['result']==result and old['inspector_id']==inspector_id
                and old['game_date']==today and old['evidence']==detail):
                return {'status':'unchanged','action_executed':False}
            self._tables()
            self.m.conn.execute("""INSERT INTO containment_inspections
                (world_id,enclosure_id,check_id,result,inspector_id,game_date,evidence)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(world_id,enclosure_id,check_id)
                DO UPDATE SET result=excluded.result,
                inspector_id=excluded.inspector_id,
                game_date=excluded.game_date,evidence=excluded.evidence""",
                (self.m.world_id,enclosure_id,check_id,result,
                 inspector_id,today,detail))
            self.m.event(today,'containment_inspection_declared',{
                'enclosure_id':enclosure_id,'site_id':enclosure['definition']['location_id'],
                'check_id':check_id,'result':result,'inspector_id':inspector_id,
                'evidence':detail,'self_reported':True,
                'actual_physical_safety_verified':False,
                'action_executed':False,'api_calls':0})
            return {'status':'recorded','enclosure_id':enclosure_id,
                    'check_id':check_id,'result':result,'self_reported':True,
                    'action_executed':False}

    def site(self,site_id):
        if type(site_id) is not str or site_id not in SITE_IDS:
            raise ValueError('サイトは nublar または sorna です。')
        day=self.g.context()['date']
        _,entities=self.m.snapshot()
        raw={}
        if self._exists():
            for item in self.m.conn.execute("""SELECT * FROM containment_inspections
                WHERE world_id=?""",(self.m.world_id,)):
                raw[(item['enclosure_id'],item['check_id'])]=dict(item)
        # Reuse the 08-02 planning projection; never convert a planned
        # connection into confirmation of actual fence energization.
        power=PowerGrid(self.g).site(site_id)
        loads={x['facility_id']:x for x in power['loads']}
        sec=entities.get('dept_security')
        head=entities.get(sec['state'].get('head_id')) if sec else None
        security=bool(sec and sec['state'].get('status')=='active'
                      and head and head['entity_type']=='person'
                      and head['state'].get('employment')=='active'
                      and head['state'].get('organization_id')=='ingen'
                      and head['state'].get('alive') is True)
        enclosures=[]
        for e in sorted(entities.values(),key=lambda x:x['entity_id']):
            if (e['entity_type']!='facility'
                or e['definition'].get('location_id')!=site_id
                or CATEGORIES.get(e['entity_id'],e['definition'].get('park_role'))
                   !='enclosure'):
                continue
            checks=[]
            for check_id in CHECKS:
                item=raw.get((e['entity_id'],check_id))
                if item:
                    age=(date.fromisoformat(day)-
                         date.fromisoformat(item['game_date'])).days
                    current=0<=age<=MAX_AGE_DAYS
                    inspector=entities.get(item['inspector_id'])
                    qualified=bool(inspector
                        and inspector['entity_type']=='person'
                        and inspector['state'].get('employment')=='active'
                        and inspector['state'].get('alive') is True
                        and inspector['state'].get('organization_id')=='ingen')
                    declared_ok=current and qualified and item['result']=='pass'
                else:
                    age=None
                    current=False
                    qualified=False
                    declared_ok=False
                checks.append({'check_id':check_id,'result':item['result'] if item else None,
                    'game_date':item['game_date'] if item else None,
                    'inspector_id':item['inspector_id'] if item else None,
                    'evidence':item['evidence'] if item else None,
                    'age_days':age,'current':current,
                    'inspector_still_qualified':qualified,'declared_ok':declared_ok})
            load=loads.get(e['entity_id'])
            planning_sufficient=bool(load and load['planning_capacity_sufficient'])
            facility_active=e['state'].get('status')=='active'
            missing=[x['check_id'] for x in checks if not x['declared_ok']]
            return_item={'enclosure_id':e['entity_id'],'name':e['name'],
                'facility_active':facility_active,
                'security_head_available':security,
                'power_connection_planned':load is not None,
                'planning_capacity_sufficient':planning_sufficient,
                'checks':checks,'missing_or_expired_checks':missing,
                'planning_review_ready':bool(facility_active and security
                    and planning_sufficient and not missing),
                'actual_fence_energized_verified':False,
                'actual_containment_verified':False,
                'animals_present_verified':False,
                'animals_released':False,
                'safety_approved':False}
            enclosures.append(return_item)
        return {'date':day,'site_id':site_id,'enclosures':enclosures,
                'inspection_validity_days':MAX_AGE_DAYS,
                'basis':'self_reported_inspections_and_planned_power_only',
                'action_executed':False,'api_calls':0,'read_only':True}

    def overview(self):
        return {'date':self.g.context()['date'],
                'sites':[self.site(x) for x in SITE_IDS],
                'action_executed':False,'api_calls':0,'read_only':True}
