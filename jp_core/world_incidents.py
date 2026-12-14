"""07-12: deterministic, opt-in, state-driven autonomous world incidents.

Incidents are operational observations and warnings, not invented physical
damage, injury, weather or unauthorized changes to projects and finances.
Every opened/escalated/closed occurrence includes verifiable causal evidence.
No AI requests, randomness, background work or external systems.
"""
import json
from datetime import date

from .simulation import ANNUAL_SALARY, DAILY_ACTIVE_FACILITY_COST


class WorldIncidents:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self,name):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS world_incident_config (
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
        )""")
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS world_incidents (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            rule_id TEXT NOT NULL,
            subject_id TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('open','resolved')),
            severity INTEGER NOT NULL CHECK(severity BETWEEN 1 AND 3),
            opened_date TEXT NOT NULL,
            updated_date TEXT NOT NULL,
            resolved_date TEXT,
            acknowledged INTEGER NOT NULL CHECK(acknowledged IN (0,1)),
            occurrences INTEGER NOT NULL,
            evidence_json TEXT NOT NULL,
            PRIMARY KEY(world_id,rule_id,subject_id)
        )""")

    def enabled(self):
        if not self._exists('world_incident_config'):
            return False
        r=self.m.conn.execute("""SELECT enabled FROM world_incident_config
            WHERE world_id=?""",(self.m.world_id,)).fetchone()
        return bool(r and r['enabled'])

    def set_enabled(self,enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self.m.transaction():
            now=self.g.context()['date']
            if self.enabled()==enabled:
                return self.status()
            self._tables()
            self.m.conn.execute("""INSERT INTO world_incident_config(world_id,enabled)
                VALUES(?,?) ON CONFLICT(world_id) DO UPDATE SET enabled=excluded.enabled""",
                (self.m.world_id,int(enabled)))
            self.m.event(now,'world_incident_setting',{
                'enabled':enabled,'action_executed':False,'api_calls':0})
            return self.status()

    def _first_activation_date(self,entity_id,current_day):
        # Project completion creates the facility's first active day. Scenario
        # facilities without such a record are assumed active since world start.
        row=self.m.conn.execute("""SELECT game_date FROM events
            WHERE world_id=? AND game_date<=? AND event_type='project_completed'
            AND json_extract(payload_json,'$.entity_id')=?
            ORDER BY id DESC LIMIT 1""",
            (self.m.world_id,current_day,entity_id)).fetchone()
        if row:
            return row['game_date']
        row=self.m.conn.execute("""SELECT game_date FROM events
            WHERE world_id=? AND event_type='scenario_created'
            ORDER BY id LIMIT 1""",(self.m.world_id,)).fetchone()
        if row:
            return row['game_date']
        return current_day

    def _observations(self,day):
        """Pure read of authoritative game state on a successful game day."""
        _,entities=self.m.snapshot()
        company=entities['ingen']['state']
        inventory=company.get('inventory',{})
        active_facilities=sorted(
            (e for e in entities.values() if e['entity_type']=='facility'
             and e['state'].get('status')=='active'),
            key=lambda e:e['entity_id'])
        running_projects=sorted(
            (e for e in entities.values() if e['entity_type'] in ('research','facility')
             and e['state'].get('status') in ('running','building')),
            key=lambda e:e['entity_id'])
        observations={}

        def put(rule,subject,severity,evidence):
            observations[(rule,subject)]={
                'rule_id':rule,'subject_id':subject,'severity':severity,
                'evidence':evidence}

        # Maintenance is an advisory based on service interval, NOT evidence
        # of actual corrosion or mechanical damage.
        for facility in active_facilities:
            start=self._first_activation_date(facility['entity_id'],day)
            age=max(0,(date.fromisoformat(day)-date.fromisoformat(start)).days)
            if age>=30:
                put('maintenance_review_due',facility['entity_id'],
                    2 if age>=60 else 1,
                    {'facility_status':'active','active_days':age,
                     'start_date':start,'inspection_interval_days':30,
                     'assumption':'game_balance_inspection_interval'})

        # Seven days' supply target is a game-balance assumption. Only
        # running research with actual material requirements can trigger it.
        for project in running_projects:
            if project['entity_type']!='research':
                continue
            units=project['state'].get('resource_units_per_day',0)
            if units<=0:
                continue
            available=max(0,inventory.get('lab_supplies',0))
            days_cover=available//units
            if days_cover<7:
                put('research_supply_pressure',project['entity_id'],
                    2 if days_cover<=2 else 1,
                    {'resource':'lab_supplies','current_units':available,
                     'daily_units':units,'days_of_cover':days_cover,
                     'target_days':7,'project_status':'running'})

        # A security coverage advisory is not a claim an intrusion happened.
        security=entities.get('dept_security')
        head=(entities.get(security['state'].get('head_id'))
              if security else None)
        security_active=bool(security and security['state'].get('status')=='active'
                             and head and head['entity_type']=='person'
                             and head['state'].get('employment')=='active'
                             and head['state'].get('alive') is True
                             and head['state'].get('organization_id')=='ingen')
        if active_facilities and not security_active:
            put('security_coverage_gap','ingen',1,{
                'active_facilities':[e['entity_id'] for e in active_facilities],
                'department_id':'dept_security','department_operational':False})

        # Only an explicit simulated weather state can cause a storm warning.
        # Do not fabricate real weather or infer a storm from the calendar.
        for loc in sorted(
                (e for e in entities.values() if e['entity_type']=='location'
                 and e['state'].get('weather_condition')=='storm'),
                key=lambda e:e['entity_id']):
            exposed=[e['entity_id'] for e in active_facilities
                     if e['definition'].get('location_id')==loc['entity_id']]
            if exposed:
                put('storm_exposure',loc['entity_id'],2,{
                    'weather_condition':'storm','source':'explicit_world_state',
                    'active_facilities':exposed})

        # Money runway is a forecast alert; no automatic financing or charge.
        active_annual=company['staff_count']*ANNUAL_SALARY
        for p in entities.values():
            st=p['state']
            if (p['entity_type']=='person' and p['entity_id']!='player'
                and st.get('employment')=='active' and st.get('alive') is True
                and st.get('organization_id')=='ingen'
                and 'annual_salary_cents' in st):
                active_annual+=st['annual_salary_cents']-ANNUAL_SALARY
        daily_cost=(active_annual+364)//365
        daily_cost+=len(active_facilities)*DAILY_ACTIVE_FACILITY_COST
        daily_cost+=sum(e['state']['daily_cost_cents'] for e in running_projects)
        cash=company['cash_cents']
        if daily_cost>0 and cash<daily_cost*14:
            put('cash_runway_pressure','ingen',
                2 if cash<daily_cost*3 else 1,
                {'cash_cents':cash,'estimated_daily_cost_cents':daily_cost,
                 'estimated_days_cover':cash//daily_cost,
                 'threshold_days':14,'basis':'current_cost_run_rate_only'})
        return observations

    def _row(self,rule_id,subject_id):
        if not self._exists('world_incidents'):
            return None
        return self.m.conn.execute("""SELECT * FROM world_incidents
            WHERE world_id=? AND rule_id=? AND subject_id=?""",
            (self.m.world_id,rule_id,subject_id)).fetchone()

    def tick(self):
        """Called only after a successful day advance, inside its transaction."""
        with self.m.transaction():
            now=self.g.context()['date']
            if not self.enabled():
                return {'status':'disabled','date':now,'opened':[],
                        'escalated':[],'resolved':[],'api_calls':0}
            # At most one tick per actual world game day; a saved marker is
            # required even when no incident was found.
            seen=self.m.conn.execute("""SELECT 1 FROM events WHERE world_id=?
                AND game_date=? AND event_type='world_incident_daily_cycle'
                LIMIT 1""",(self.m.world_id,now)).fetchone()
            if seen:
                return {'status':'unchanged','date':now,'opened':[],
                        'escalated':[],'resolved':[],'api_calls':0}
            observations=self._observations(now)
            self._tables()
            existing={(r['rule_id'],r['subject_id']):dict(r) for r in
                      self.m.conn.execute("""SELECT * FROM world_incidents
                      WHERE world_id=? AND status='open'""",(self.m.world_id,))}
            result={'status':'processed','date':now,'opened':[],
                    'escalated':[],'resolved':[],'api_calls':0,
                    'action_executed':False,'external_work_executed':False}
            for key,ob in sorted(observations.items()):
                old=self._row(*key)
                if old is not None and old['status']=='open':
                    age=(date.fromisoformat(now)-date.fromisoformat(old['opened_date'])).days
                    desired=min(3,max(ob['severity'],2 if age>=7 else 1,
                                      3 if age>=30 else 1))
                    if desired>old['severity']:
                        self.m.conn.execute("""UPDATE world_incidents SET
                            severity=?,updated_date=?,evidence_json=?
                            WHERE world_id=? AND rule_id=? AND subject_id=?""",
                            (desired,now,json.dumps(ob['evidence'],ensure_ascii=False),
                             self.m.world_id,*key))
                        payload={**ob,'severity':desired,
                                 'previous_severity':old['severity'],
                                 'opened_date':old['opened_date'],
                                 'reason':'unresolved_duration_or_increased_exposure',
                                 'action_executed':False}
                        self.m.event(now,'world_incident_escalated',payload)
                        result['escalated'].append(payload)
                    elif json.loads(old['evidence_json'])!=ob['evidence']:
                        # A continuing incident's live evidence must remain
                        # current, even when severity is unchanged. Do not
                        # manufacture a second "incident opened" event.
                        self.m.conn.execute("""UPDATE world_incidents SET
                            updated_date=?,evidence_json=?
                            WHERE world_id=? AND rule_id=? AND subject_id=?""",
                            (now,json.dumps(ob['evidence'],ensure_ascii=False),
                             self.m.world_id,*key))
                    continue
                occurrences=old['occurrences']+1 if old else 1
                self.m.conn.execute("""INSERT INTO world_incidents
                    (world_id,rule_id,subject_id,status,severity,opened_date,
                     updated_date,resolved_date,acknowledged,occurrences,evidence_json)
                    VALUES(?,?,?,'open',?,?,?,NULL,0,?,?)
                    ON CONFLICT(world_id,rule_id,subject_id) DO UPDATE SET
                    status='open',severity=excluded.severity,
                    opened_date=excluded.opened_date,updated_date=excluded.updated_date,
                    resolved_date=NULL,acknowledged=0,
                    occurrences=excluded.occurrences,evidence_json=excluded.evidence_json""",
                    (self.m.world_id,*key,ob['severity'],now,now,occurrences,
                     json.dumps(ob['evidence'],ensure_ascii=False)))
                payload={**ob,'opened_date':now,'occurrences':occurrences,
                         'action_executed':False,'external_work_executed':False}
                self.m.event(now,'world_incident_opened',payload)
                result['opened'].append(payload)
            for key,old in sorted(existing.items()):
                if key in observations:
                    continue
                self.m.conn.execute("""UPDATE world_incidents
                    SET status='resolved',resolved_date=?,updated_date=?
                    WHERE world_id=? AND rule_id=? AND subject_id=?""",
                    (now,now,self.m.world_id,*key))
                payload={'rule_id':old['rule_id'],'subject_id':old['subject_id'],
                         'opened_date':old['opened_date'],'resolved_date':now,
                         'reason':'trigger_condition_cleared',
                         'action_executed':False,'external_work_executed':False}
                self.m.event(now,'world_incident_resolved',payload)
                result['resolved'].append(payload)
            self.m.event(now,'world_incident_daily_cycle',{
                'opened':len(result['opened']),'escalated':len(result['escalated']),
                'resolved':len(result['resolved']),'api_calls':0})
            return result

    def status(self,limit=100):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        rows=[]
        if self._exists('world_incidents'):
            rows=[{**{k:r[k] for k in (
                    'rule_id','subject_id','status','severity','opened_date',
                    'updated_date','resolved_date','acknowledged','occurrences')},
                    'evidence':json.loads(r['evidence_json'])}
                  for r in self.m.conn.execute("""SELECT * FROM world_incidents
                    WHERE world_id=? ORDER BY
                    CASE WHEN status='open' THEN 0 ELSE 1 END,
                    severity DESC,updated_date DESC,rule_id,subject_id
                    LIMIT ?""",(self.m.world_id,limit))]
        return {'enabled':self.enabled(),'date':self.g.context()['date'],
                'incidents':rows,'action_executed':False,'api_calls':0}

    def history(self,limit=30):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        return [{'date':r['game_date'],'event_type':r['event_type'],
                 **json.loads(r['payload_json'])} for r in
                self.m.conn.execute("""SELECT game_date,event_type,payload_json
                  FROM events WHERE world_id=? AND event_type IN (
                  'world_incident_opened','world_incident_escalated',
                  'world_incident_resolved','world_incident_acknowledged')
                  ORDER BY id DESC LIMIT ?""",(self.m.world_id,limit))]

    def acknowledge(self,rule_id,subject_id):
        """Executive acknowledgment only. It is NOT physical remediation."""
        if not (type(rule_id) is str and type(subject_id) is str
                and rule_id and subject_id and len(rule_id)<=80
                and len(subject_id)<=80):
            raise ValueError('有効なイベントIDと対象IDを指定してください。')
        with self.m.transaction():
            now=self.g.context()['date']
            old=self._row(rule_id,subject_id)
            if old is None or old['status']!='open':
                raise ValueError('対応中のイベントが見つかりません。')
            if old['acknowledged']:
                return {'status':'unchanged','rule_id':rule_id,
                        'subject_id':subject_id,'action_executed':False}
            self.m.conn.execute("""UPDATE world_incidents SET acknowledged=1
                WHERE world_id=? AND rule_id=? AND subject_id=?""",
                (self.m.world_id,rule_id,subject_id))
            self.m.event(now,'world_incident_acknowledged',{
                'rule_id':rule_id,'subject_id':subject_id,
                'action_executed':False,'external_work_executed':False})
            return {'status':'acknowledged','rule_id':rule_id,
                    'subject_id':subject_id,'action_executed':False}
