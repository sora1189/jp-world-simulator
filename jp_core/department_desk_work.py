"""07-05: opt-in autonomous internal drafting by active department heads.

The only automatic work is preparation of reviewable *desk drafts* from an
already approved-to-discuss, saved plan. No procurement, staffing, research,
budget decision, communications or AI invocation is performed.
"""
import json

from .organization_goals import CATALOG
from .department_plans import DepartmentPlans


class DepartmentDeskWork:
    def __init__(self, gateway):
        self.g = gateway
        self.plans = DepartmentPlans(gateway)

    def _table(self):
        self.g.m.conn.execute("""CREATE TABLE IF NOT EXISTS department_desk_work (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            plan_id TEXT NOT NULL, step_id TEXT NOT NULL,
            scope TEXT NOT NULL, head_id TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN ('draft_prepared','reviewed','cancelled')),
            prepared_date TEXT NOT NULL, payload_json TEXT NOT NULL,
            PRIMARY KEY(world_id,plan_id,step_id)
        )""")

    def _rows(self):
        present = self.g.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='department_desk_work'"
        ).fetchone()
        if not present:
            return []
        rows = self.g.m.conn.execute("""SELECT plan_id,step_id,scope,head_id,state,
            prepared_date,payload_json FROM department_desk_work WHERE world_id=?
            ORDER BY prepared_date,scope,step_id""", (self.g.m.world_id,))
        return [{**{k:r[k] for k in ('plan_id','step_id','scope','head_id','state','prepared_date')},
                 'details':json.loads(r['payload_json'])} for r in rows]

    def list(self, scope=None, limit=30):
        self.g.context()
        if scope is not None and (type(scope) is not str or scope not in CATALOG or scope=='ingen'):
            raise ValueError('有効な部門IDを指定してください。')
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Invalid desk work limit')
        rows = self._rows()
        if scope is not None:
            rows = [row for row in rows if row['scope']==scope]
        rows.sort(key=lambda x:(x['prepared_date'],x['scope'],x['step_id']), reverse=True)
        return rows[:limit]

    def acknowledge(self, plan_id, step_id):
        """Executive acknowledges a document outline, NOT the underlying work."""
        if type(plan_id) is not str or not plan_id or type(step_id) is not str:
            raise ValueError('Invalid desk draft identifier')
        with self.g.m.transaction():
            self.g.context()
            row = next((r for r in self._rows()
                        if r['plan_id']==plan_id and r['step_id']==step_id), None)
            if row is None or row['state'] != 'draft_prepared':
                raise ValueError('確認可能な下書きがありません。')
            current = self.plans.current(row['scope'])
            if (not current or current['stale'] or current['plan_id'] != plan_id
                    or current['head_id'] != row['head_id']):
                raise ValueError('元の計画が有効ではありません。')
            self.g.m.conn.execute("""UPDATE department_desk_work SET state='reviewed'
                WHERE world_id=? AND plan_id=? AND step_id=?""",
                (self.g.m.world_id,plan_id,step_id))
            self.g.m.event(self.g.context()['date'],'department_desk_reviewed',{
                'plan_id':plan_id,'step_id':step_id,'scope':row['scope'],
                'work_completed':False,'action_executed':False})
            return {'status':'reviewed','plan_id':plan_id,'step_id':step_id,
                    'work_completed':False,'action_executed':False}

    def tick(self):
        """Called once at scheduled weekly review, exactly one new draft per head."""
        with self.g.m.transaction():
            day = self.g.context()['date']
            # Never advance desk work outside a due, explicitly enabled
            # organization review. Direct repeated calls cannot skip weeks.
            enabled_table = self.g.m.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='organization_schedule'"
            ).fetchone()
            schedule = self.g.m.conn.execute(
                "SELECT enabled,next_review_date FROM organization_schedule WHERE world_id=?",
                (self.g.m.world_id,)
            ).fetchone() if enabled_table else None
            if not schedule or not schedule['enabled'] or day < schedule['next_review_date']:
                return {'date':day,'drafts_prepared':[],'drafts_cancelled':[],
                        'api_calls':0,'action_executed':False}
            self._table()
            rows = self._rows()
            prepared = []
            cancelled = []
            for scope in CATALOG:
                if scope == 'ingen':
                    continue
                current = self.plans.current(scope)
                eligible = (current and not current['stale'] and current['status']=='proposed'
                            and current['selected'] and current['head_id'])
                # Outdated drafts are an audit trail, never reusable authorities.
                for row in rows:
                    if row['scope'] != scope or row['state'] != 'draft_prepared':
                        continue
                    if eligible and row['plan_id']==current['plan_id'] and row['head_id']==current['head_id']:
                        continue
                    self.g.m.conn.execute("""UPDATE department_desk_work
                        SET state='cancelled' WHERE world_id=? AND plan_id=? AND step_id=?""",
                        (self.g.m.world_id,row['plan_id'],row['step_id']))
                    self.g.m.event(day,'department_desk_cancelled',{
                        'scope':scope,'plan_id':row['plan_id'],'step_id':row['step_id'],
                        'reason':'plan_or_head_changed','action_executed':False})
                    cancelled.append({'scope':scope,'step_id':row['step_id']})
                if not eligible:
                    continue
                selected = current['selected']
                steps = current['decision']['steps']
                existing = {row['step_id'] for row in rows
                            if row['plan_id']==current['plan_id'] and row['scope']==scope}
                for n, title in enumerate(steps,1):
                    step_id = 'step-'+str(n)
                    if step_id in existing:
                        continue
                    draft = {
                        'title':title,
                        'goal_id':selected['goal_id'],
                        'option_id':selected['id'],
                        'kind':selected['kind'],
                        'review_required':True,
                        'draft_only':True,
                        'work_completed':False,
                        'action_executed':False,
                        'api_calls':0,
                    }
                    self.g.m.conn.execute("""INSERT INTO department_desk_work
                        (world_id,plan_id,step_id,scope,head_id,state,prepared_date,payload_json)
                        VALUES(?,?,?,?,?,'draft_prepared',?,?)""",
                        (self.g.m.world_id,current['plan_id'],step_id,scope,
                         current['head_id'],day,json.dumps(draft,ensure_ascii=False)))
                    self.g.m.event(day,'department_desk_draft',{
                        'scope':scope,'head_id':current['head_id'],
                        'plan_id':current['plan_id'],'step_id':step_id,
                        'details':draft,'action_executed':False})
                    prepared.append({'scope':scope,'head_id':current['head_id'],
                                     'plan_id':current['plan_id'],'step_id':step_id})
                    break  # At most one new desk draft per department and week.
            return {'date':day,'drafts_prepared':prepared,'drafts_cancelled':cancelled,
                    'api_calls':0,'action_executed':False}
