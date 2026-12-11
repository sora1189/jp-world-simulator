"""07-01B: persistent weekly research review tasks; local, no AI or spending."""
from datetime import date, timedelta
import json
from .autonomy import signals
from .organization_memory import departments

class ActivityQueue:
    def __init__(self,gateway):
        self.g=gateway
        with self.g.m.transaction():
            self.g.context()
            self.g.m.conn.execute("""CREATE TABLE IF NOT EXISTS activity_tasks(
                world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                task_id TEXT NOT NULL, due_date TEXT NOT NULL, head_id TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('pending','review_required','completed','cancelled')),
                payload_json TEXT NOT NULL, PRIMARY KEY(world_id,task_id))""")
    def _head(self):
        _,es=self.g.m.snapshot()
        d=es['dept_research']['state']
        head=d.get('head_id')
        if d.get('status')!='active' or not head:
            return None
        try:
            return head if 'dept_research' in departments(self.g,head) else None
        except ValueError:
            return None
    def _rows(self):
        return [dict(r) for r in self.g.m.conn.execute(
            'SELECT task_id,due_date,head_id,status,payload_json FROM activity_tasks WHERE world_id=? ORDER BY due_date,task_id',
            (self.g.m.world_id,))]
    def _transition(self,row,status,day,payload):
        self.g.m.conn.execute('UPDATE activity_tasks SET status=?,payload_json=? WHERE world_id=? AND task_id=?',
            (status,json.dumps(payload,ensure_ascii=False),self.g.m.world_id,row['task_id']))
        self.g.m.event(day,'activity_transition',{'task_id':row['task_id'],'from':row['status'],'to':status,'details':payload})
    def _schedule(self,day,head):
        due=(date.fromisoformat(day)+timedelta(days=7)).isoformat()
        # Use a distinct deterministic sequence if an earlier appointment was cancelled.
        seq=len(self._rows())+1
        tid='research-review-'+str(seq)
        self.g.m.conn.execute('INSERT INTO activity_tasks VALUES(?,?,?,?,?,?)',
            (self.g.m.world_id,tid,due,head,'pending','{}'))
        self.g.m.event(day,'activity_scheduled',{'task_id':tid,'head_id':head,'due_date':due})
    def tick(self):
        """Reconcile at actual current game date; coalesce missed weekly reviews."""
        with self.g.m.transaction():
            day=self.g.context()['date']
            head=self._head()
            candidates=signals(self.g)
            rows=self._rows()
            for row in rows:
                if row['status'] not in ('pending','review_required'):
                    continue
                if row['head_id']!=head:
                    self._transition(row,'cancelled',day,{'reason':'responsibility_changed'})
                elif row['status']=='pending' and row['due_date']<=day:
                    # Keep weekly audit records, but only one outstanding identical report.
                    duplicate=next((r for r in rows if r['status']=='review_required' and r['head_id']==head
                        and json.loads(r['payload_json'])['candidates']==candidates),None)
                    payload={'observed_date':day,'candidates':candidates}
                    if duplicate and candidates:
                        payload['duplicate_of']=duplicate['task_id']
                    self._transition(row,'review_required' if candidates and not duplicate else 'completed',day,payload)
                elif row['status']=='review_required':
                    previous=json.loads(row['payload_json'])
                    if previous['candidates']!=candidates:
                        self._transition(row,'cancelled',day,{'reason':'candidate_set_changed'})
            if head and not any(r['status']=='pending' and r['head_id']==head for r in self._rows()):
                self._schedule(day,head)
            return self.list()
    def list(self,limit=20):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Invalid task limit')
        rows=self.g.m.conn.execute("""SELECT task_id,due_date,head_id,status,payload_json FROM activity_tasks
            WHERE world_id=? ORDER BY CASE WHEN status IN ('pending','review_required') THEN 0 ELSE 1 END,
            due_date DESC,task_id DESC LIMIT ?""",(self.g.m.world_id,limit))
        return [{**{k:r[k] for k in ('task_id','due_date','head_id','status')},
                 'details':json.loads(r['payload_json'])} for r in rows]
    def acknowledge(self,task_id):
        """Acknowledge a report, NOT approve or execute any suggested action."""
        with self.g.m.transaction():
            day=self.g.context()['date']
            row=next((r for r in self._rows() if r['task_id']==task_id),None)
            if not row or row['status']!='review_required':
                raise ValueError('No outstanding review report')
            payload=json.loads(row['payload_json'])
            if self._head()!=row['head_id'] or signals(self.g)!=payload['candidates']:
                raise ValueError('Report is stale; run /activities')
            self._transition(row,'completed',day,{**payload,'acknowledged':True})
            return {'task_id':task_id,'status':'completed','action_executed':False}
