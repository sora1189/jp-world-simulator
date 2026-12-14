"""07-09 deterministic, opt-in internal desk-work substitution and restoration.

Only explicitly enrolled employees in the same department are eligible to
temporarily cover desk documentation when its owner is absent. This never
approves physical work, spending, project starts or new employment.
"""
import json
from .organization_goals import CATALOG
from .project_staffing import assignments


class StaffHandoff:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def _exists(self,table):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone())

    def _tables(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS staff_handoff_config(
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
        )""")
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS staff_handoff_priority(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            scope TEXT NOT NULL,
            priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 5),
            PRIMARY KEY(world_id,scope)
        )""")
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS staff_task_owners(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            plan_id TEXT NOT NULL,step_id TEXT NOT NULL,
            owner_id TEXT NOT NULL,
            transfers INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(world_id,plan_id,step_id)
        )""")

    def enabled(self):
        if not self._exists('staff_handoff_config'):
            return False
        row=self.m.conn.execute(
            "SELECT enabled FROM staff_handoff_config WHERE world_id=?",
            (self.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def set_enabled(self,enabled):
        if type(enabled) is not bool:
            raise ValueError('有効/無効はbool型で指定してください。')
        with self.m.transaction():
            self.g.context()
            self._tables()
            old=self.enabled()
            if old != enabled:
                self.m.conn.execute("""INSERT INTO staff_handoff_config VALUES(?,?)
                    ON CONFLICT(world_id) DO UPDATE SET enabled=excluded.enabled""",
                    (self.m.world_id,int(enabled)))
                self.m.event(self.g.context()['date'],'staff_handoff_setting',
                             {'enabled':enabled,'external_work_executed':False})
            return self.status()

    def set_priority(self,scope,priority):
        if type(scope) is not str or scope not in CATALOG or scope=='ingen':
            raise ValueError('有効な部門を指定してください。')
        if type(priority) is not int or not 1<=priority<=5:
            raise ValueError('優先度は1～5の整数です。')
        with self.m.transaction():
            self.g.context()
            self._tables()
            old=self.priority(scope)
            if old != priority:
                self.m.conn.execute("""INSERT INTO staff_handoff_priority VALUES(?,?,?)
                    ON CONFLICT(world_id,scope) DO UPDATE SET priority=excluded.priority""",
                    (self.m.world_id,scope,priority))
                self.m.event(self.g.context()['date'],'staff_handoff_priority_changed',
                             {'scope':scope,'priority':priority,'external_work_executed':False})
            return {'scope':scope,'priority':self.priority(scope)}

    def priority(self,scope):
        if not self._exists('staff_handoff_priority'):
            return 3
        r=self.m.conn.execute("""SELECT priority FROM staff_handoff_priority
            WHERE world_id=? AND scope=?""",(self.m.world_id,scope)).fetchone()
        return r['priority'] if r else 3

    def ordered_scopes(self):
        # Stable order on ties; no change to original behavior when disabled.
        scopes=[s for s in CATALOG if s!='ingen']
        if not self.enabled():
            return scopes
        return sorted(scopes,key=lambda s:(-self.priority(s),scopes.index(s)))

    def owner(self,task):
        if not self._exists('staff_task_owners'):
            return task['person_id']
        row=self.m.conn.execute("""SELECT owner_id FROM staff_task_owners
            WHERE world_id=? AND plan_id=? AND step_id=?""",
            (self.m.world_id,task['plan_id'],task['step_id'])).fetchone()
        return row['owner_id'] if row else task['person_id']

    def _person_member(self,pid,scope,members,entities):
        found=next((x for x in members if x['person_id']==pid and x['scope']==scope),None)
        if not found:
            return None
        person=entities.get(pid)
        if not person or person['entity_type']!='person' or pid=='player':
            return None
        st=person['state']
        if st.get('employment')!='active' or st.get('alive') is not True or st.get('organization_id')!='ingen':
            return None
        if any(e['entity_type']=='organization' and
               e['definition'].get('parent_id')=='ingen' and
               e['entity_id']!=scope and e['state'].get('head_id')==pid
               for e in entities.values()):
            return None
        return found

    def consider(self,task,members,entities,busy,wellbeing,day):
        """Return (effective_person_id, transition), called during staff tick.

        Call only after current plan/head validity check and inside an existing
        game day transaction. Reassignment is a single SQLite update; original
        task progress and completion never reset. One task per person preserved.
        """
        assigned={x['person_id'] for x in assignments(self.m)}
        owner=self.owner(task)
        current=task['person_id']
        scope=task['scope']
        owner_member=self._person_member(owner,scope,members,entities)
        current_member=self._person_member(current,scope,members,entities)
        owner_ready=bool(owner_member and owner not in assigned and
                         wellbeing.status_for(owner,day)['can_work'])
        current_ready=bool(current_member and current not in assigned and
                           wellbeing.status_for(current,day)['can_work'])
        if current==owner and current_ready:
            return current,None
        if current!=owner and current_ready and not owner_ready:
            return current,None
        if not self.enabled():
            return current,None
        # No automatic switch merely because a higher-skill worker exists.
        # Prefer restoring the original owner when they return, otherwise
        # hand off to a free colleague in the SAME department.
        candidates=[]
        if current!=owner and owner_ready and owner not in busy:
            candidates=[owner_member]
        else:
            for m in members:
                pid=m['person_id']
                if pid==current or pid in busy or pid in assigned:
                    continue
                if not self._person_member(pid,scope,members,entities):
                    continue
                if not wellbeing.status_for(pid,day)['can_work']:
                    continue
                candidates.append(m)
        if not candidates:
            return current,None
        from .staff_operations import PREFERRED_SKILL
        preferred=PREFERRED_SKILL[scope]
        candidates.sort(key=lambda m:(m['person_id']!=owner,
                                      m['skill']!=preferred,-m['level'],m['person_id']))
        replacement=candidates[0]['person_id']
        self._tables()
        self.m.conn.execute("""INSERT OR IGNORE INTO staff_task_owners
            (world_id,plan_id,step_id,owner_id,transfers)
            VALUES(?,?,?,?,0)""",
            (self.m.world_id,task['plan_id'],task['step_id'],owner))
        self.m.conn.execute("""UPDATE staff_task_owners SET transfers=transfers+1
            WHERE world_id=? AND plan_id=? AND step_id=?""",
            (self.m.world_id,task['plan_id'],task['step_id']))
        self.m.conn.execute("""UPDATE internal_staff_tasks SET person_id=?
            WHERE world_id=? AND plan_id=? AND step_id=? AND status='running'""",
            (replacement,self.m.world_id,task['plan_id'],task['step_id']))
        # Attendance was recorded before desk task handoff this day.
        # Restore the released worker's recovery and charge fatigue to the
        # person who will actually perform the documentation task.
        wellbeing.reconcile_reassignment(current,day,False)
        wellbeing.reconcile_reassignment(replacement,day,True)
        restoring=(replacement==owner)
        transition={'scope':scope,'plan_id':task['plan_id'],'step_id':task['step_id'],
                    'owner_id':owner,'from_id':current,'to_id':replacement,
                    'reason':'owner_returned' if restoring else 'unavailable_worker',
                    'retained_progress_units':task['progress_units'],
                    'external_work_executed':False,'action_executed':False}
        self.m.event(day,'internal_staff_task_restored' if restoring else
                     'internal_staff_task_handed_off',transition)
        return replacement,transition

    def history(self,limit=30):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        rows=self.m.conn.execute("""SELECT game_date,event_type,payload_json FROM events
            WHERE world_id=? AND event_type IN
            ('internal_staff_task_handed_off','internal_staff_task_restored')
            ORDER BY id DESC LIMIT ?""",(self.m.world_id,limit))
        return [{'date':r['game_date'],'event_type':r['event_type'],
                 **json.loads(r['payload_json'])} for r in rows]

    def status(self):
        day=self.g.context()['date']
        priorities={s:self.priority(s) for s in CATALOG if s!='ingen'}
        active=[]
        if self._exists('staff_task_owners') and self._exists('internal_staff_tasks'):
            active=[dict(r) for r in self.m.conn.execute("""SELECT o.plan_id,o.step_id,
                o.owner_id,t.person_id AS current_worker,o.transfers,t.scope,
                t.progress_units,t.required_units
                FROM staff_task_owners o JOIN internal_staff_tasks t
                ON o.world_id=t.world_id AND o.plan_id=t.plan_id
                AND o.step_id=t.step_id WHERE o.world_id=? AND t.status='running'
                ORDER BY t.scope,t.plan_id,t.step_id""",(self.m.world_id,))]
        return {'enabled':self.enabled(),'date':day,'priorities':priorities,
                'temporary_assignments':active,'action_executed':False,'api_calls':0}
