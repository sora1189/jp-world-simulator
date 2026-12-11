"""07-02D: deterministic goal review and persistent replanning signals."""
import json
from datetime import date,timedelta
from .goals import Goals
from .plans import Plans,options
from .personality import PROFILES

class GoalCycle:
    def __init__(self,gateway):
        self.g=gateway
        self.goals=Goals(gateway)
        self.plans=Plans(gateway)
        with self.g.m.transaction():
            self.g.context()
            self.g.m.conn.execute("""CREATE TABLE IF NOT EXISTS personal_cycles(
                world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                person_id TEXT NOT NULL, updated_date TEXT NOT NULL, payload_json TEXT NOT NULL,
                PRIMARY KEY(world_id,person_id))""")
    def _prior(self,pid):
        r=self.g.m.conn.execute('SELECT payload_json FROM personal_cycles WHERE world_id=? AND person_id=?',
            (self.g.m.world_id,pid)).fetchone()
        return json.loads(r['payload_json']) if r else None
    def _evaluate(self,pid,day):
        goals=self.goals.review(pid)['goals']
        choices=options(self.g,pid)
        current=self.plans.current(pid)
        status=None
        selected=None
        plan_id=None
        if current:
            plan_id=current['plan_id']
            selected=current['selected']
            if self.g.m.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_activities'").fetchone():
                r=self.g.m.conn.execute('SELECT status FROM personal_activities WHERE world_id=? AND plan_id=?',
                    (self.g.m.world_id,plan_id)).fetchone()
                status=r['status'] if r else None
        # Rejected plans are not retried unchanged. An explicit change of
        # available candidate or goal evidence is required to unblock them.
        prior=self._prior(pid)
        ids=[c['id'] for c in choices]
        if not choices:
            state='waiting_for_conditions' if any(g['status']!='achieved' for g in goals) else 'goals_achieved'
        elif not current:
            state='planning_required'
        elif not current['stale']:
            state={'rejected':'rejected_hold','executed':'action_recorded','draft_prepared':'draft_ready',
                   'discussion_requested':'discussion_pending','approval_required':'approval_pending',
                   'cancelled':'cancelled_hold'}.get(status,'plan_available' if selected else 'no_recommendation')
        elif status=='rejected' and selected in choices:
            state='rejected_hold'
        elif status in ('draft_prepared','discussion_requested') and selected in choices:
            state='draft_ready' if status=='draft_prepared' else 'discussion_pending'
        else:
            state='planning_required'
        # A running research project with no resource shortage needs no new plan.
        return {'person_id':pid,'state':state,'goals':goals,'candidate_ids':ids,
                'latest_plan_id':plan_id,'activity_status':status,'api_calls':0}
    def tick(self):
        with self.g.m.transaction():
            day=self.g.context()['date']
            _,es=self.g.m.snapshot()
            for pid in PROFILES:
                e=es.get(pid,{})
                s=e.get('state',{})
                prior=self._prior(pid)
                if s.get('employment')!='active' or s.get('alive') is not True or s.get('organization_id')!='ingen':
                    if prior is None: continue
                    payload={'person_id':pid,'state':'unavailable','goals':[],'candidate_ids':[],
                             'latest_plan_id':None,'activity_status':None,'api_calls':0}
                else:
                    payload=self._evaluate(pid,day)
                if payload!=prior:
                    self.g.m.conn.execute("""INSERT INTO personal_cycles VALUES(?,?,?,?)
                        ON CONFLICT(world_id,person_id) DO UPDATE SET updated_date=excluded.updated_date,
                        payload_json=excluded.payload_json""",
                        (self.g.m.world_id,pid,day,json.dumps(payload,ensure_ascii=False)))
                    self.g.m.event(day,'personal_cycle_changed',payload)
            return self.list()
    def list(self):
        self.g.context()
        rows=self.g.m.conn.execute('SELECT updated_date,payload_json FROM personal_cycles WHERE world_id=? ORDER BY person_id',
            (self.g.m.world_id,))
        return [{'updated_date':r['updated_date'],**json.loads(r['payload_json'])} for r in rows]
    def requests(self):
        return [r for r in self.list() if r['state']=='planning_required']
    def history(self,pid,limit=20):
        self.g.context()
        if pid not in PROFILES or type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Invalid history request')
        rows=self.g.m.conn.execute("""SELECT id,game_date,payload_json FROM events
            WHERE world_id=? AND event_type='personal_cycle_changed' AND game_date<=? ORDER BY id DESC""",
            (self.g.m.world_id,self.g.context()['date']))
        result=[]
        for r in rows:
            p=json.loads(r['payload_json'])
            if p['person_id']==pid:
                result.append({'event_id':r['id'],'game_date':r['game_date'],**p})
                if len(result)==limit: break
        return result
