"""07-06: real, time-based INTERNAL documentation work by assigned employees.

An employee must be explicitly enrolled in exactly one active InGen department.
Daily progress is deterministic and consumes one named employee's daily desk
capacity. Completing an internal plan review does NOT complete research, execute
a selected plan step, purchase anything, or grant external authority.

This is game-design simulation, not canon character aptitude or working hours.
"""
import json

from .department_plans import DepartmentPlans
from .organization_goals import CATALOG, OrganizationGoals

SKILLS = ('analysis', 'administration', 'technical', 'operations')
# Explicit game-balance assumptions; not canonical character credentials.
PREFERRED_SKILL = {
    'dept_research':'analysis', 'dept_finance':'analysis',
    'dept_admin':'administration', 'dept_construction':'technical',
    'dept_security':'operations', 'dept_care':'operations',
    'dept_logistics':'operations', 'dept_control':'technical',
    'dept_tourism':'administration',
}
WORK_UNITS = 4


class StaffOperations:
    def __init__(self, gateway):
        self.g = gateway
        self.plans = DepartmentPlans(gateway)
        self.goals = OrganizationGoals(gateway)

    def _tables(self):
        conn = self.g.m.conn
        conn.execute("""CREATE TABLE IF NOT EXISTS internal_staff_members (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL,
            scope TEXT NOT NULL,
            skill TEXT NOT NULL,
            level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 5),
            PRIMARY KEY(world_id,person_id)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS internal_staff_tasks (
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            plan_id TEXT NOT NULL, step_id TEXT NOT NULL,
            scope TEXT NOT NULL, head_id TEXT NOT NULL, person_id TEXT NOT NULL,
            title TEXT NOT NULL, skill TEXT NOT NULL,
            progress_units INTEGER NOT NULL,
            required_units INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('running','completed','cancelled')),
            started_date TEXT NOT NULL, finished_date TEXT,
            PRIMARY KEY(world_id,plan_id,step_id)
        )""")

    def _members(self):
        if not self.g.m.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='internal_staff_members'"
        ).fetchone():
            return []
        return [dict(row) for row in self.g.m.conn.execute(
            "SELECT person_id,scope,skill,level FROM internal_staff_members WHERE world_id=? ORDER BY scope,person_id",
            (self.g.m.world_id,))]

    def _rows(self):
        if not self.g.m.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='internal_staff_tasks'"
        ).fetchone():
            return []
        return [dict(row) for row in self.g.m.conn.execute(
            """SELECT plan_id,step_id,scope,head_id,person_id,title,skill,
            progress_units,required_units,status,started_date,finished_date
            FROM internal_staff_tasks WHERE world_id=?
            ORDER BY started_date,scope,step_id""", (self.g.m.world_id,))]

    def _valid_employee(self, person_id, scope, entities):
        person = entities.get(person_id)
        if not person or person_id == 'player' or person['entity_type'] != 'person':
            return False
        st = person['state']
        if (st.get('employment') != 'active' or st.get('alive') is not True
                or st.get('organization_id') != 'ingen'):
            return False
        for entity in entities.values():
            if (entity['entity_type'] == 'organization'
                    and entity['definition'].get('parent_id') == 'ingen'
                    and entity['state'].get('head_id') == person_id
                    and entity['entity_id'] != scope):
                return False
        return True

    def enroll(self, person_id, scope, skill, level):
        if (type(person_id) is not str or not person_id
                or type(scope) is not str or scope not in CATALOG or scope == 'ingen'):
            raise ValueError('有効な職員と部門を指定してください。')
        if skill not in SKILLS or type(skill) is not str:
            raise ValueError('能力区分が不正です。')
        if type(level) is not int or not 1 <= level <= 5:
            raise ValueError('能力値は1～5の整数です。')
        with self.g.m.transaction():
            _, es = self.g.m.snapshot()
            view = self.goals.view(scope)
            if view['organization_status'] != 'active' or not view['responsible_person_id']:
                raise ValueError('責任者が有効な稼働部門のみ配属可能です。')
            if not self._valid_employee(person_id, scope, es):
                raise ValueError('有効なInGen職員、または本人の担当部門ではありません。')
            self._tables()
            existing = next((x for x in self._members() if x['person_id'] == person_id), None)
            if existing:
                if existing == {'person_id':person_id,'scope':scope,'skill':skill,'level':level}:
                    return {'status':'unchanged',**existing,'action_executed':False}
                raise ValueError('既に登録された職員です。解除後に再配属してください。')
            self.g.m.conn.execute(
                'INSERT INTO internal_staff_members VALUES(?,?,?,?,?)',
                (self.g.m.world_id,person_id,scope,skill,level))
            self.g.m.event(self.g.context()['date'],'internal_staff_enrolled',{
                'person_id':person_id,'scope':scope,'skill':skill,'level':level,
                'provenance':'executive_gameplay_setting','action_executed':False})
            return {'status':'enrolled','person_id':person_id,'scope':scope,
                    'skill':skill,'level':level,'action_executed':False}

    def release(self, person_id):
        if type(person_id) is not str or not person_id:
            raise ValueError('職員IDを指定してください。')
        with self.g.m.transaction():
            self.g.context()
            existing = next((x for x in self._members() if x['person_id'] == person_id), None)
            if not existing:
                raise ValueError('登録された職員ではありません。')
            from .staff_handoff import StaffHandoff
            handoff=StaffHandoff(self.g)
            if any(t['status']=='running' and
                   (t['person_id']==person_id or handoff.owner(t)==person_id)
                   for t in self._rows()):
                raise ValueError('進行中の作業または代行中の元担当業務があります。完了または失効後に解除してください。')
            from .project_staffing import assignments
            if any(a['person_id']==person_id for a in assignments(self.g.m)):
                raise ValueError('研究・建設プロジェクトの担当中は登録解除できません。')
            self.g.m.conn.execute('DELETE FROM internal_staff_members WHERE world_id=? AND person_id=?',
                                  (self.g.m.world_id,person_id))
            self.g.m.event(self.g.context()['date'],'internal_staff_released',{
                'person_id':person_id,'scope':existing['scope']})
            return {'status':'released','person_id':person_id}

    def cancel_task(self, plan_id, step_id):
        """Explicit executive cancellation; the same plan step is not restarted."""
        if (type(plan_id) is not str or not plan_id or type(step_id) is not str
                or not step_id.startswith('step-')):
            raise ValueError('有効な内部作業IDを指定してください。')
        with self.g.m.transaction():
            self.g.context()
            task = next((t for t in self._rows()
                         if t['plan_id']==plan_id and t['step_id']==step_id),None)
            if not task or task['status']!='running':
                raise ValueError('進行中の作業がありません。')
            day = self.g.context()['date']
            self.g.m.conn.execute("""UPDATE internal_staff_tasks
                SET status='cancelled',finished_date=?
                WHERE world_id=? AND plan_id=? AND step_id=?""",
                (day,self.g.m.world_id,plan_id,step_id))
            self.g.m.event(day,'internal_staff_task_cancelled',{
                'plan_id':plan_id,'step_id':step_id,
                'person_id':task['person_id'],'reason':'executive_cancelled',
                'external_work_executed':False,'action_executed':False})
            return {'status':'cancelled','plan_id':plan_id,'step_id':step_id,
                    'action_executed':False}

    def roster(self, scope=None):
        self.g.context()
        if scope is not None and (type(scope) is not str or scope not in CATALOG or scope=='ingen'):
            raise ValueError('有効な部門IDを指定してください。')
        rows = self._members()
        tasks = self._rows()
        from .project_staffing import assignments
        on_projects = {a['person_id'] for a in assignments(self.g.m)}
        _, es = self.g.m.snapshot()
        return [{**m, 'active':self._valid_employee(m['person_id'],m['scope'],es),
                 'busy':m['person_id'] in on_projects or
                        any(t['person_id']==m['person_id'] and t['status']=='running'
                            for t in tasks),
                 'project_assigned':m['person_id'] in on_projects}
                for m in rows if scope is None or m['scope']==scope]

    def tasks(self, scope=None, limit=30):
        self.g.context()
        if scope is not None and (type(scope) is not str or scope not in CATALOG or scope=='ingen'):
            raise ValueError('有効な部門IDを指定してください。')
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('件数は1～100の整数です。')
        rows = self._rows()
        result = [r for r in rows if scope is None or r['scope']==scope]
        result.sort(key=lambda r:(r['started_date'],r['scope'],r['step_id']),reverse=True)
        from .staff_handoff import StaffHandoff
        handoff=StaffHandoff(self.g)
        return [{**r,'percent':100*r['progress_units']//r['required_units'],
                 'owner_id':handoff.owner(r),
                 'temporarily_assigned':handoff.owner(r)!=r['person_id'],
                 'work_type':'internal_plan_documentation',
                 'external_work_executed':False} for r in result[:limit]]

    def completed_reports(self, limit=100):
        """Completed internal-work reports awaiting executive acknowledgement."""
        self.g.context()
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('件数は1～100の整数です。')
        reviewed = set()
        for row in self.g.m.conn.execute("""SELECT payload_json FROM events WHERE world_id=?
            AND game_date<=? AND event_type='internal_staff_task_reviewed'""",
            (self.g.m.world_id,self.g.context()['date'])):
            p=json.loads(row['payload_json'])
            reviewed.add((p['plan_id'],p['step_id']))
        return [{**task,'report_type':'internal_plan_documentation',
                 'research_project_completed':False}
                for task in self.tasks(limit=100)
                if task['status']=='completed'
                and (task['plan_id'],task['step_id']) not in reviewed][:limit]

    def acknowledge(self, plan_id, step_id):
        """Acknowledge internal desk work report without approving an external action."""
        if (type(plan_id) is not str or not plan_id or type(step_id) is not str
                or not step_id.startswith('step-')):
            raise ValueError('有効な内部作業IDを指定してください。')
        with self.g.m.transaction():
            item=next((t for t in self._rows()
                       if t['plan_id']==plan_id and t['step_id']==step_id),None)
            if item is None or item['status']!='completed':
                raise ValueError('完了済みの内部作業がありません。')
            if not any(t['plan_id']==plan_id and t['step_id']==step_id
                       for t in self.completed_reports()):
                raise ValueError('この内部作業報告はすでに確認されています。')
            self.g.m.event(self.g.context()['date'],'internal_staff_task_reviewed',{
                'plan_id':plan_id,'step_id':step_id,'person_id':item['person_id'],
                'scope':item['scope'],'external_work_executed':False,
                'action_executed':False})
            return {'status':'reviewed','plan_id':plan_id,'step_id':step_id,
                    'external_work_executed':False,'action_executed':False}

    def _schedule_on(self):
        if not self.g.m.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='organization_schedule'"
        ).fetchone():
            return False
        row = self.g.m.conn.execute(
            'SELECT enabled FROM organization_schedule WHERE world_id=?',
            (self.g.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def tick(self):
        """One game day, within the existing advance transaction; idempotent."""
        with self.g.m.transaction():
            day = self.g.context()['date']
            if not self._schedule_on():
                return {'date':day,'status':'disabled','started':[],'progressed':[],
                        'completed':[],'cancelled':[],'action_executed':False,'api_calls':0}
            self._tables()
            # One tick per world/day even when called manually or after reload.
            prior = self.g.m.conn.execute("""SELECT payload_json FROM events
                WHERE world_id=? AND game_date=? AND event_type='internal_staff_daily_cycle'
                ORDER BY id DESC LIMIT 1""",(self.g.m.world_id,day)).fetchone()
            if prior:
                return {'date':day,'status':'unchanged',
                        'cycle':json.loads(prior['payload_json']),
                        'action_executed':False,'api_calls':0}
            members = self._members()
            rows = self._rows()
            _, entities = self.g.m.snapshot()
            result = {'date':day,'status':'processed','started':[],'progressed':[],
                      'completed':[],'cancelled':[],'action_executed':False,'api_calls':0}
            from .project_staffing import assignments, available_slots
            from .staff_wellbeing import StaffWellbeing
            from .staff_handoff import StaffHandoff
            from .staff_optimizer import StaffOptimizer
            wellbeing=StaffWellbeing(self.g)
            handoff=StaffHandoff(self.g)
            optimizer=StaffOptimizer(self.g)
            project_people = {r['person_id'] for r in assignments(self.g.m)}
            busy = {r['person_id'] for r in rows if r['status']=='running'} | project_people
            # Process only departments with registered staff or open tasks.
            # This keeps long game-date advances fast even with many idle units.
            relevant = {m['scope'] for m in members} | {
                r['scope'] for r in rows if r['status']=='running'
            }
            for scope in optimizer.ordered_scopes(handoff.ordered_scopes()):
                if scope not in relevant:
                    continue
                current = self.plans.current(scope)
                eligible = (current is not None and not current['stale']
                            and current['status']=='proposed' and current['selected']
                            and current['head_id']
                            and self.goals.view(scope)['responsible_person_id']==current['head_id'])
                running = [r for r in rows if r['scope']==scope and r['status']=='running']
                # Do not run or continue external work: only desk review of existing step titles.
                for task in running:
                    valid = (eligible and task['plan_id']==current['plan_id']
                             and task['head_id']==current['head_id']
                             and self._valid_employee(task['person_id'],scope,entities)
                             and task['person_id'] not in project_people
                             and any(m['person_id']==task['person_id'] and m['scope']==scope
                                     for m in members))
                    if not valid:
                        self.g.m.conn.execute("""UPDATE internal_staff_tasks SET status='cancelled',
                            finished_date=? WHERE world_id=? AND plan_id=? AND step_id=?""",
                            (day,self.g.m.world_id,task['plan_id'],task['step_id']))
                        self.g.m.event(day,'internal_staff_task_cancelled',{
                            'plan_id':task['plan_id'],'step_id':task['step_id'],
                            'person_id':task['person_id'],'reason':'plan_or_staff_changed',
                            'external_work_executed':False})
                        result['cancelled'].append({'person_id':task['person_id'],
                                                     'step_id':task['step_id']})
                        busy.discard(task['person_id'])
                        continue
                    # 07-09: on absence, a qualified free colleague in
                    # the same department may cover the internal document.
                    # The original owner returns when next available.
                    worker,transition=handoff.consider(
                        task,members,entities,busy,wellbeing,day)
                    if transition:
                        busy.discard(task['person_id'])
                        busy.add(worker)
                        task['person_id']=worker
                        result.setdefault('handed_off',[]).append(transition)
                    if not wellbeing.status_for(worker,day)['can_work']:
                        continue
                    member = next(m for m in members if m['person_id']==worker)
                    # Skills are explicitly recorded gameplay ratings, not AI opinions.
                    rate = (1 + (member['level']-1)//2
                            if member['skill']==task['skill'] else 1)
                    new_units = min(task['required_units'],task['progress_units']+rate)
                    done = new_units >= task['required_units']
                    self.g.m.conn.execute("""UPDATE internal_staff_tasks
                        SET progress_units=?,status=?,finished_date=?
                        WHERE world_id=? AND plan_id=? AND step_id=?""",
                        (new_units,'completed' if done else 'running',
                         day if done else None,self.g.m.world_id,task['plan_id'],task['step_id']))
                    event = 'internal_staff_task_completed' if done else 'internal_staff_task_progressed'
                    self.g.m.event(day,event,{
                        'plan_id':task['plan_id'],'step_id':task['step_id'],
                        'person_id':task['person_id'],'units':new_units,
                        'required_units':task['required_units'],
                        'work_type':'internal_plan_documentation',
                        'external_work_executed':False,'action_executed':False})
                    result['completed' if done else 'progressed'].append({
                        'person_id':task['person_id'],'step_id':task['step_id'],'units':new_units})
                    # Never start another task for this worker on the completion day.
                if running or not eligible:
                    continue
                # Named and anonymous project slots share the same total
                # InGen headcount; never create a desk assignment when full.
                if available_slots(self.g.m, entities) <= 0:
                    continue
                used = {r['step_id'] for r in rows
                        if r['plan_id']==current['plan_id'] and r['scope']==scope}
                step = next((('step-'+str(i), title) for i,title in
                             enumerate(current['decision']['steps'],1)
                             if 'step-'+str(i) not in used),None)
                if not step:
                    continue
                # Worker selection is deterministic, from explicitly enrolled staff only.
                available = [m for m in members if m['scope']==scope and m['person_id'] not in busy
                             and self._valid_employee(m['person_id'],scope,entities)
                             and wellbeing.status_for(m['person_id'],day)['can_work']]
                if not available:
                    continue
                required_skill = PREFERRED_SKILL[scope]
                ranking=optimizer.ranked_workers(scope,available,day) if optimizer.enabled() else []
                if optimizer.enabled():
                    if not ranking:
                        continue
                    member=ranking[0]
                else:
                    available.sort(key=lambda m:(m['skill']!=required_skill,
                                                  -m['level'],m['person_id']))
                    member=available[0]
                sid,title = step
                self.g.m.conn.execute("""INSERT INTO internal_staff_tasks
                    (world_id,plan_id,step_id,scope,head_id,person_id,title,skill,
                     progress_units,required_units,status,started_date,finished_date)
                    VALUES(?,?,?,?,?,?,?,?,?,?,'running',?,NULL)""",
                    (self.g.m.world_id,current['plan_id'],sid,scope,current['head_id'],
                     member['person_id'],title,required_skill,0,WORK_UNITS,day))
                self.g.m.event(day,'internal_staff_task_started',{
                    'scope':scope,'plan_id':current['plan_id'],'step_id':sid,
                    'person_id':member['person_id'],'work_type':'internal_plan_documentation',
                    'external_work_executed':False,'action_executed':False})
                result['started'].append({'scope':scope,'person_id':member['person_id'],
                                          'step_id':sid})
                if optimizer.enabled():
                    optimizer.audit(scope,current['plan_id'],sid,member,ranking,day)
                busy.add(member['person_id'])
            # Keep events meaningful: no daily event for idle worlds with no staff.
            # Persist a processed-day marker even when all registered
            # employees are occupied by a real project. Repeated same-day
            # calls must never silently start extra internal work.
            if members or any(result[key] for key in ('started','progressed','completed','cancelled')):
                self.g.m.event(day,'internal_staff_daily_cycle',result)
            return result
