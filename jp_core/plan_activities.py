"""07-02C: turn valid saved plans into dated, non-economic activities."""
import json
from datetime import date,timedelta
from .plans import Plans
from .personality import PROFILES

class PlanActivities:
    def __init__(self,gateway):
        self.g=gateway
        self.plans=Plans(gateway)
        with self.g.m.transaction():
            self.g.context()
            self.g.m.conn.execute("""CREATE TABLE IF NOT EXISTS personal_activities(
                world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                plan_id TEXT NOT NULL, person_id TEXT NOT NULL, due_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','approval_required','draft_prepared','discussion_requested','cancelled','executed','rejected')),
                payload_json TEXT NOT NULL, PRIMARY KEY(world_id,plan_id))""")
    def _get(self,plan_id):
        r=self.g.m.conn.execute('SELECT * FROM personal_activities WHERE world_id=? AND plan_id=?',
            (self.g.m.world_id,plan_id)).fetchone()
        return dict(r) if r else None
    def _set(self,row,status,day,details):
        self.g.m.conn.execute('UPDATE personal_activities SET status=?,payload_json=? WHERE world_id=? AND plan_id=?',
            (status,json.dumps(details,ensure_ascii=False),self.g.m.world_id,row['plan_id']))
        self.g.m.event(day,'personal_activity_transition',{'plan_id':row['plan_id'],'person_id':row['person_id'],
            'from':row['status'],'to':status,'details':details})
    def tick(self):
        with self.g.m.transaction():
            day=self.g.context()['date']
            for pid in PROFILES:
                current=self.plans.current(pid)
                rows=self.g.m.conn.execute("""SELECT * FROM personal_activities WHERE world_id=? AND person_id=?
                    AND status IN ('pending','approval_required')""",(self.g.m.world_id,pid)).fetchall()
                for r in rows:
                    if not current or current['stale'] or current['plan_id']!=r['plan_id']:
                        self._set(r,'cancelled',day,{'reason':'plan_changed_or_stale'})
                if not current or current['stale'] or current['status']!='proposed':
                    continue
                plan_id=current['plan_id']
                selected=current['selected']
                row=self._get(plan_id)
                if not row:
                    # Start at first observation, never backdate legacy saved plans.
                    due=(date.fromisoformat(day)+timedelta(days=1)).isoformat()
                    self.g.m.conn.execute('INSERT INTO personal_activities VALUES(?,?,?,?,?,?)',
                        (self.g.m.world_id,plan_id,pid,due,'pending','{}'))
                    self.g.m.event(day,'personal_activity_scheduled',{'plan_id':plan_id,'person_id':pid,'due_date':due})
                elif row['status']=='pending' and row['due_date']<=day:
                    kind=selected['kind']
                    status={'executive_request':'approval_required','draft_only':'draft_prepared',
                            'discussion_only':'discussion_requested'}[kind]
                    # Only the saved outline is prepared, not its hypothetical steps executed.
                    self._set(row,status,day,{'observed_date':day,'title':selected['title'],
                        'outline':current['decision']['steps'],'action_executed':False})
            return self.list()
    def list(self,limit=30):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100: raise ValueError('Invalid limit')
        rows=self.g.m.conn.execute("""SELECT * FROM personal_activities WHERE world_id=?
            ORDER BY CASE WHEN status IN ('pending','approval_required') THEN 0 ELSE 1 END,
            due_date DESC,plan_id LIMIT ?""",(self.g.m.world_id,limit))
        return [{**{k:r[k] for k in ('plan_id','person_id','due_date','status')},
                 'details':json.loads(r['payload_json'])} for r in rows]
    def _request(self,plan_id):
        row=self._get(plan_id)
        if not row or row['status']!='approval_required': raise ValueError('承認待ちの活動がありません。')
        current=self.plans.current(row['person_id'])
        if not current or current['stale'] or current['plan_id']!=plan_id:
            raise ValueError('計画が古くなっています。再評価してください。')
        if current['selected']['kind']!='executive_request': raise ValueError('Not an executive request')
        return row,current
    def preview(self,plan_id):
        with self.g.m.transaction():
            _,current=self._request(plan_id)
            return current['selected']
    def approve(self,plan_id,expected):
        with self.g.m.transaction():
            row,current=self._request(plan_id)
            if current['selected']!=expected: raise ValueError('Request changed')
            proposal=self.g.propose(json.dumps(expected['option']['command']))
            result=self.g.approve(proposal['token'])
            self._set(row,'executed',self.g.context()['date'],{'result':result,'action_executed':True})
            return result
    def reject(self,plan_id):
        with self.g.m.transaction():
            row,_=self._request(plan_id)
            self._set(row,'rejected',self.g.context()['date'],{'action_executed':False})
            return {'status':'rejected','plan_id':plan_id}
