"""Phase 07-10: opt-in, deterministic internal-work priority and staffing.

The optimizer only chooses the order of already approved department-plan desk
reviews and an eligible employee for a newly started internal documentation
task. It NEVER creates plans, grants project permissions, buys stock, hires,
reassigns departments, or calls Gemini. OFF is the legacy default.
"""
from .organization_goals import CATALOG, OrganizationGoals
from .staff_handoff import StaffHandoff
from .staff_wellbeing import StaffWellbeing
from .project_staffing import assignments, available_slots, active_desk
from .department_plans import DepartmentPlans
from .staff_operations import PREFERRED_SKILL


class StaffOptimizer:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m
        self.goals=OrganizationGoals(gateway)
        self.handoff=StaffHandoff(gateway)
        self.wellbeing=StaffWellbeing(gateway)
        self.plans=DepartmentPlans(gateway)

    def _exists(self,table):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone())

    def _table(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS staff_optimizer_config(
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1))
        )""")

    def enabled(self):
        if not self._exists('staff_optimizer_config'):
            return False
        row=self.m.conn.execute(
            "SELECT enabled FROM staff_optimizer_config WHERE world_id=?",
            (self.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def set_enabled(self,enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self.m.transaction():
            self.g.context()
            prior=self.enabled()
            if prior != enabled:
                self._table()
                self.m.conn.execute("""INSERT INTO staff_optimizer_config
                    (world_id,enabled) VALUES(?,?)
                    ON CONFLICT(world_id) DO UPDATE SET enabled=excluded.enabled""",
                    (self.m.world_id,int(enabled)))
                self.m.event(self.g.context()['date'],'staff_optimizer_setting',{
                    'enabled':enabled,'external_work_executed':False,
                    'action_executed':False,'api_calls':0})
            return self.status()

    def _scope_score(self,scope,position):
        # Human-chosen departmental priorities take precedence over
        # provisional goal scores. Each score part is auditable.
        goals=self.goals.view(scope)['goals']
        active=[x for x in goals if x['status'] not in ('blocked','achieved')]
        goal_priority=max((g['priority'] for g in active),default=0)
        priority=self.handoff.priority(scope)
        score=priority*100+goal_priority
        return {'scope':scope,'priority':priority,'goal_priority':goal_priority,
                'score':score,'original_order':position}

    def ordered_scopes(self,scopes):
        if not self.enabled():
            return list(scopes)
        ranks=[self._scope_score(scope,i) for i,scope in enumerate(scopes)]
        ranks.sort(key=lambda r:(-r['score'],r['original_order']))
        return [x['scope'] for x in ranks]

    def ranked_workers(self,scope,members,day):
        """Caller has already excluded busy/unemployed/absent members.

        Score is a gameplay heuristic, not a factual character evaluation.
        Skill suitability dominates, competence follows, then fatigue, and
        employee ID is the deterministic tie-breaker.
        """
        rated=[]
        preferred=PREFERRED_SKILL[scope]
        for m in members:
            attendance=self.wellbeing.status_for(m['person_id'],day)
            if not attendance['can_work']:
                continue
            matching=m['skill']==preferred
            fatigue=attendance['fatigue'] if self.wellbeing.enabled() else 0
            score=(100 if matching else 0)+m['level']*15-fatigue//2
            rated.append({**m,'score':score,'matching_skill':matching,
                          'fatigue_before':fatigue})
        return sorted(rated,key=lambda x:(-x['score'],x['person_id']))

    def _schedule_on(self):
        if not self._exists('organization_schedule'):
            return False
        row=self.m.conn.execute("""SELECT enabled FROM organization_schedule
            WHERE world_id=?""",(self.m.world_id,)).fetchone()
        return bool(row and row['enabled'])

    def preview(self,scope):
        """Read-only: never create an assignment or trigger an AI request."""
        if type(scope) is not str or scope=='ingen' or scope not in CATALOG:
            raise ValueError('有効な部門IDを指定してください。')
        day=self.g.context()['date']
        world,entities=self.m.snapshot()
        plan=self.plans.current(scope)
        view=self.goals.view(scope)
        valid=bool(plan and not plan['stale'] and plan['status']=='proposed'
                   and plan['selected'] and plan['head_id']
                   and plan['head_id']==view['responsible_person_id'])
        running=[]
        used=set()
        if self._exists('internal_staff_tasks'):
            running=[dict(r) for r in self.m.conn.execute(
                """SELECT plan_id,step_id,person_id,progress_units,status
                FROM internal_staff_tasks WHERE world_id=? AND scope=?
                AND status='running' ORDER BY step_id""",(self.m.world_id,scope))]
            if valid:
                used={r['step_id'] for r in self.m.conn.execute(
                    """SELECT step_id FROM internal_staff_tasks
                    WHERE world_id=? AND plan_id=? AND scope=?""",
                    (self.m.world_id,plan['plan_id'],scope))}
        step=None
        if valid and not running:
            step=next(({'step_id':'step-'+str(i),'title':title}
                       for i,title in enumerate(plan['decision']['steps'],1)
                       if 'step-'+str(i) not in used),None)
        occupied=set(active_desk(self.m))
        occupied|={a['person_id'] for a in assignments(self.m)}
        # An original owner on temporary leave retains ownership of a
        # delegated internal task and cannot be advertised as a free worker.
        if self._exists('staff_task_owners') and self._exists('internal_staff_tasks'):
            occupied|={r['owner_id'] for r in self.m.conn.execute(
                """SELECT o.owner_id FROM staff_task_owners o
                JOIN internal_staff_tasks t ON o.world_id=t.world_id
                AND o.plan_id=t.plan_id AND o.step_id=t.step_id
                WHERE o.world_id=? AND t.status='running'""",
                (self.m.world_id,))}
        available=[]
        if self._exists('internal_staff_members'):
            from .staff_operations import StaffOperations
            ops=StaffOperations(self.g)
            members=[dict(r) for r in self.m.conn.execute(
                """SELECT person_id,scope,skill,level FROM internal_staff_members
                WHERE world_id=? AND scope=?""",(self.m.world_id,scope))]
            eligible=[m for m in members if m['person_id'] not in occupied
                      and ops._valid_employee(m['person_id'],scope,entities)]
            available=self.ranked_workers(scope,eligible,day)
        slots=available_slots(self.m,entities)
        reasons=[]
        if not self._schedule_on():
            reasons.append('organization_scheduler_off')
        if not valid:
            reasons.append('valid_plan_required')
        elif running:
            reasons.append('task_already_running')
        elif step is None:
            reasons.append('no_unstarted_plan_steps')
        if slots<=0:
            reasons.append('no_global_staff_capacity')
        if not available:
            reasons.append('no_available_department_worker')
        rank=self._scope_score(scope,list(CATALOG).index(scope))
        return {'date':day,'scope':scope,'optimizer_enabled':self.enabled(),
                'department_priority':rank['priority'],
                'goal_priority':rank['goal_priority'],'department_score':rank['score'],
                'next_step':step,'running':running,'free_staff_slots':slots,
                'candidates':available,'recommended_person_id':
                    available[0]['person_id'] if not reasons else None,
                'ready':not reasons,'blocked_reasons':reasons,
                'action_executed':False,'external_work_executed':False,'api_calls':0}

    def status(self):
        day=self.g.context()['date']
        scopes=[s for s in CATALOG if s!='ingen']
        return {'date':day,'enabled':self.enabled(),
                'scope_order':self.ordered_scopes(scopes),
                'scores':[self._scope_score(s,i) for i,s in enumerate(scopes)],
                'action_executed':False,'external_work_executed':False,'api_calls':0}

    def audit(self,scope,plan_id,step_id,worker,ranking,day):
        """Write audit only after an actual internal task was started."""
        self.m.event(day,'staff_optimizer_assigned',{
            'scope':scope,'plan_id':plan_id,'step_id':step_id,
            'person_id':worker['person_id'],'score':worker['score'],
            'skill_matching':worker['matching_skill'],
            'fatigue_before':worker['fatigue_before'],
            'candidate_count':len(ranking),
            'external_work_executed':False,'action_executed':False,'api_calls':0})

    def history(self,limit=30):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        return [{'date':r['game_date'],**__import__('json').loads(r['payload_json'])}
                for r in self.m.conn.execute(
                    """SELECT game_date,payload_json FROM events
                    WHERE world_id=? AND event_type='staff_optimizer_assigned'
                    ORDER BY id DESC LIMIT ?""",(self.m.world_id,limit))]
