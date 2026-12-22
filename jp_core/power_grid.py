"""Phase 08-02: explicit, world-scoped island electrical plan and load budget.

The entries below are *executive-configured planning parameters*, not actual
electricity measurements. The engine observes authoritative facility status
and does not simulate generation, fuel, fences, damage, cash or automatic
construction. An overloaded source never claims successful load coverage.
"""
from .park_operations import SITE_IDS, CATEGORIES


class PowerGrid:
    MAX_KW=1_000_000

    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self):
        return bool(self.m.conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='park_power_config'""").fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS park_power_config(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            facility_id TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN('generator','load')),
            rated_kw INTEGER NOT NULL CHECK(rated_kw>0 AND rated_kw<=1000000),
            source_id TEXT,
            PRIMARY KEY(world_id,facility_id),
            CHECK((role='generator' AND source_id IS NULL) OR
                  (role='load' AND source_id IS NOT NULL))
        )""")

    def _facility(self,entities,facility_id):
        if type(facility_id) is not str or not facility_id or len(facility_id)>80:
            raise ValueError('施設IDが不正です。')
        entity=entities.get(facility_id)
        if not entity or entity['entity_type']!='facility':
            raise ValueError('施設が存在しません。')
        site=entity['definition'].get('location_id')
        if site not in SITE_IDS:
            raise ValueError('対象施設はヌブラル島またはソルナ島内である必要があります。')
        return entity,site

    def _kw(self,value):
        if type(value) is not int or not 1<=value<=self.MAX_KW:
            raise ValueError('容量・需要は1～1000000kWの整数で指定してください。')

    def _records(self):
        if not self._exists():
            return {}
        rows=self.m.conn.execute("""SELECT * FROM park_power_config
            WHERE world_id=? ORDER BY facility_id""",(self.m.world_id,))
        return {r['facility_id']:dict(r) for r in rows}

    def generator(self,facility_id,capacity_kw):
        """Human-only registration of a nameplate planning capacity."""
        self._kw(capacity_kw)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            facility,site=self._facility(entities,facility_id)
            role=CATEGORIES.get(facility_id,facility['definition'].get('park_role'))
            if role!='power':
                raise ValueError('発電設備として登録された施設だけ設定できます。')
            record=self._records().get(facility_id)
            if record and record['role']=='load':
                raise ValueError('負荷設定済みの施設は発電設備に変更できません。')
            if record and record['rated_kw']==capacity_kw:
                return {'status':'unchanged','facility_id':facility_id,
                        'action_executed':False}
            self._tables()
            self.m.conn.execute("""INSERT INTO park_power_config
                (world_id,facility_id,role,rated_kw,source_id)
                VALUES(?,?,'generator',?,NULL)
                ON CONFLICT(world_id,facility_id)
                DO UPDATE SET rated_kw=excluded.rated_kw""",
                (self.m.world_id,facility_id,capacity_kw))
            self.m.event(day,'park_power_generator_planned',{
                'facility_id':facility_id,'site_id':site,
                'capacity_kw':capacity_kw,'planning_only':True,
                'no_physical_operation':True,'api_calls':0})
            return {'status':'recorded','facility_id':facility_id,
                    'capacity_kw':capacity_kw,'planning_only':True,
                    'action_executed':False}

    def connect(self,facility_id,source_id,demand_kw):
        """Human-only plan of a facility's named source and rated load."""
        self._kw(demand_kw)
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            load,site=self._facility(entities,facility_id)
            generator,source_site=self._facility(entities,source_id)
            if facility_id==source_id:
                raise ValueError('設備自身を供給源にできません。')
            if site!=source_site:
                raise ValueError('異なる島の施設を直接接続できません。')
            records=self._records()
            source=records.get(source_id)
            if not source or source['role']!='generator':
                raise ValueError('供給元の容量設定が必要です。')
            role=CATEGORIES.get(facility_id,load['definition'].get('park_role'))
            if role=='power':
                raise ValueError('発電設備を負荷設備として登録できません。')
            old=records.get(facility_id)
            if old and old['role']=='generator':
                raise ValueError('発電設備を負荷に変更できません。')
            if (old and old['source_id']==source_id
                and old['rated_kw']==demand_kw):
                return {'status':'unchanged','facility_id':facility_id,
                        'action_executed':False}
            self._tables()
            self.m.conn.execute("""INSERT INTO park_power_config
                (world_id,facility_id,role,rated_kw,source_id)
                VALUES(?,?,'load',?,?)
                ON CONFLICT(world_id,facility_id)
                DO UPDATE SET rated_kw=excluded.rated_kw,
                source_id=excluded.source_id""",
                (self.m.world_id,facility_id,demand_kw,source_id))
            self.m.event(day,'park_power_load_planned',{
                'facility_id':facility_id,'site_id':site,
                'source_id':source_id,'demand_kw':demand_kw,
                'planning_only':True,'no_physical_operation':True,
                'api_calls':0})
            return {'status':'recorded','facility_id':facility_id,
                    'source_id':source_id,'demand_kw':demand_kw,
                    'planning_only':True,'action_executed':False}

    def disconnect(self,facility_id):
        with self.m.transaction():
            day=self.g.context()['date']
            _,entities=self.m.snapshot()
            _,site=self._facility(entities,facility_id)
            old=self._records().get(facility_id)
            if not old:
                return {'status':'unchanged','facility_id':facility_id,
                        'action_executed':False}
            if old['role']!='load':
                raise ValueError('発電容量設定は切断できません。')
            self.m.conn.execute("""DELETE FROM park_power_config
                WHERE world_id=? AND facility_id=? AND role='load'""",
                (self.m.world_id,facility_id))
            self.m.event(day,'park_power_load_disconnected',{
                'facility_id':facility_id,'site_id':site,
                'previous_source_id':old['source_id'],
                'planning_only':True,'no_physical_operation':True,
                'api_calls':0})
            return {'status':'disconnected','facility_id':facility_id,
                    'planning_only':True,'action_executed':False}

    def site(self,site_id):
        if type(site_id) is not str or site_id not in SITE_IDS:
            raise ValueError('対象サイトは nublar または sorna です。')
        day=self.g.context()['date']
        _,entities=self.m.snapshot()
        site=entities.get(site_id)
        if not site or site['entity_type']!='location':
            raise ValueError('サイトが存在しません。')
        rows=self._records()
        members={key:(record,entities.get(key)) for key,record in rows.items()
                 if entities.get(key) is not None
                 and entities[key]['entity_type']=='facility'
                 and entities[key]['definition'].get('location_id')==site_id}
        generators=[]
        loads=[]
        for source_id,(conf,source) in sorted(members.items()):
            if conf['role']!='generator':
                continue
            active=source['state'].get('status')=='active'
            attached=[(lid,lc,entity) for lid,(lc,entity) in members.items()
                      if lc['role']=='load' and lc['source_id']==source_id]
            connected_demand=sum(lc['rated_kw'] for _,lc,load_entity in attached
                                 if load_entity['state'].get('status')=='active')
            peak_capacity=conf['rated_kw']
            generators.append({
                'facility_id':source_id,'configured_capacity_kw':peak_capacity,
                'facility_active':active,'connected_active_demand_kw':connected_demand,
                'unused_capacity_kw':peak_capacity-connected_demand,
                'overloaded':connected_demand>peak_capacity,
                'loads_configured':len(attached)})
        indexed={x['facility_id']:x for x in generators}
        for fid,(conf,entity) in sorted(members.items()):
            if conf['role']!='load':
                continue
            active=entity['state'].get('status')=='active'
            source=indexed.get(conf['source_id'])
            source_active=bool(source and source['facility_active'])
            capacity_sufficient=bool(source and not source['overloaded'])
            if not active:
                condition='facility_inactive'
            elif not source_active:
                condition='source_inactive_or_missing'
            elif not capacity_sufficient:
                condition='source_overloaded'
            else:
                condition='capacity_plan_sufficient'
            loads.append({
                'facility_id':fid,'source_id':conf['source_id'],
                'configured_demand_kw':conf['rated_kw'],
                'facility_active':active,
                'planning_capacity_sufficient':condition=='capacity_plan_sufficient',
                'condition':condition})
        # No load or generator data is a known-unknown, never safety approval.
        missing_source=[x['facility_id'] for x in loads
                        if x['condition']=='source_inactive_or_missing']
        overloaded=[x['facility_id'] for x in generators if x['overloaded']]
        return {'date':day,'site_id':site_id,'generators':generators,
                'loads':loads,
                'configured_capacity_kw':sum(x['configured_capacity_kw']
                                              for x in generators),
                'connected_active_demand_kw':sum(
                    x['configured_demand_kw'] for x in loads if x['facility_active']),
                'overloaded_source_ids':overloaded,
                'unavailable_load_ids':missing_source,
                'is_plan_complete':bool(generators and loads)
                      and all(x['planning_capacity_sufficient'] for x in loads),
                'actual_power_verified':False,
                'fuel_availability_verified':False,
                'electrical_safety_verified':False,
                'automated_switching_enabled':False,
                'assumption':'executive_planning_values_only_not_measured_power',
                'action_executed':False,'api_calls':0,'read_only':True}

    def overview(self):
        return {'date':self.g.context()['date'],
                'sites':[self.site(site) for site in SITE_IDS],
                'action_executed':False,'api_calls':0,'read_only':True}
