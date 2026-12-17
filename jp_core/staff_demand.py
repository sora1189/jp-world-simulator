"""07-11: deterministic, read-only workforce-demand and shortage scenarios.

This module NEVER hires, moves, dismisses, appoints, funds a project, creates
a plan or calls an AI. Results are transparent staffing estimates based only
on current project seats, active documentation and selected department plans.
Future fatigue accumulation, hiring, project completion and plan changes are
NOT simulated; forecasts are conditional what-if snapshots.
"""
from datetime import date, timedelta

from .organization_goals import CATALOG, OrganizationGoals
from .department_plans import DepartmentPlans
from .project_staffing import assignments, active_desk, capacity_report
from .staff_operations import StaffOperations, PREFERRED_SKILL
from .staff_wellbeing import StaffWellbeing
from .staff_handoff import StaffHandoff

MAX_HORIZON=30


class StaffDemand:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m
        self.ops=StaffOperations(gateway)
        self.plans=DepartmentPlans(gateway)
        self.goals=OrganizationGoals(gateway)
        self.wellbeing=StaffWellbeing(gateway)
        self.handoff=StaffHandoff(gateway)

    def _exists(self,table):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,)).fetchone())

    def _members(self,entities):
        return [m for m in self.ops._members()
                if self.ops._valid_employee(m['person_id'],m['scope'],entities)]

    def _tasks(self):
        return [r for r in self.ops._rows() if r['status']=='running']

    def _plan_work(self,scope,all_tasks):
        current=self.plans.current(scope)
        view=self.goals.view(scope)
        eligible=bool(current and not current['stale'] and
                      current['status']=='proposed' and current['selected']
                      and current['head_id'] and
                      current['head_id']==view['responsible_person_id'])
        running=[t for t in all_tasks if t['scope']==scope]
        used=set()
        if eligible:
            used={t['step_id'] for t in self.ops._rows()
                  if t['plan_id']==current['plan_id'] and t['scope']==scope}
        todo=[('step-'+str(i)) for i,_ in
              enumerate(current['decision']['steps'],1)
              if 'step-'+str(i) not in used] if eligible else []
        # One running task per department at most. A valid plan contributes
        # one hypothetical concurrent desk seat, even with many steps.
        need=1 if running or todo else 0
        return {'active_plan_id':current['plan_id'] if eligible else None,
                'plan_valid':eligible,'running_tasks':len(running),
                'pending_steps':len(todo),'demand_slots':need}

    def _project_by_scope(self,entities):
        projects={}
        total=0
        for entity in entities.values():
            if entity['entity_type'] not in ('research','facility'):
                continue
            state=entity['state']
            if state.get('status') not in ('running','building'):
                continue
            seats=state.get('assigned_staff',0)
            if not seats:
                continue
            scope=('dept_research' if entity['entity_type']=='research'
                   else 'dept_construction')
            projects[scope]=projects.get(scope,0)+seats
            total+=seats
        return projects,total

    def analyze(self,horizon=7,scope=None):
        """No SQLite writes/events; inspect a maximum 30 calendar-day window."""
        if type(horizon) is not int or not 1<=horizon<=MAX_HORIZON:
            raise ValueError('予測期間は1～30の整数（日数）で指定してください。')
        if scope is not None and (type(scope) is not str or
                                  scope not in CATALOG or scope=='ingen'):
            raise ValueError('有効な部門IDを指定してください。')
        now=self.g.context()['date']
        _,entities=self.m.snapshot()
        all_members=self._members(entities)
        tasks=self._tasks()
        named_assignments=assignments(self.m)
        project_workers={x['person_id'] for x in named_assignments}
        desk_workers=active_desk(self.m)
        owner_workers={self.handoff.owner(t) for t in tasks}
        occupied=desk_workers|project_workers|owner_workers
        project_seats_by_scope,project_seats=self._project_by_scope(entities)
        capacity=capacity_report(self.g)
        total=capacity['employee_slots']
        # Include *all* departments for a truthful global hiring estimate,
        # even when caller requests a single department drilldown.
        rows=[]
        for department in CATALOG:
            if department=='ingen':
                continue
            plan=self._plan_work(department,tasks)
            roster=[m for m in all_members if m['scope']==department]
            locked=[m for m in roster if m['person_id'] in occupied]
            free=[m for m in roster if m['person_id'] not in occupied]
            expected=[]
            for offset in range(1,horizon+1):
                day=(date.fromisoformat(now)+timedelta(days=offset)).isoformat()
                can=[m['person_id'] for m in free if
                     self.wellbeing.status_for(m['person_id'],day)['can_work']]
                expected.append({'day':day,'eligible_workers':len(can),
                                 'staff_ids':can,
                                 'shortage':bool(plan['pending_steps'] and
                                                  not plan['running_tasks'] and not can)})
            unmet_days=sum(x['shortage'] for x in expected)
            no_free=bool(plan['pending_steps'] and not plan['running_tasks'] and not free)
            reasons=[]
            if plan['demand_slots']:
                if not roster:
                    reasons.append('no_registered_department_staff')
                elif no_free:
                    reasons.append('all_department_staff_committed')
                elif unmet_days:
                    reasons.append('scheduled_unavailability')
                if capacity['free_slots']<=0 and plan['pending_steps'] and not plan['running_tasks']:
                    reasons.append('no_company_capacity')
            view=self.goals.view(department)
            goals=[x['priority'] for x in view['goals']
                   if x['status'] not in ('achieved','blocked')]
            rows.append({
                'scope':department,
                'department_priority':self.handoff.priority(department),
                'goal_priority':max(goals,default=0),
                'registered_staff':len(roster),
                'committed_staff':len(locked),
                'free_named_staff':len(free),
                'project_seats':project_seats_by_scope.get(department,0),
                **plan,
                'uncovered_days':unmet_days,'calendar':expected,
                'shortage_reasons':reasons
            })
        # Running desk work is already counted in capacity and must not
        # consume a second hypothetical seat. Only *not yet started*
        # departmental work contributes to additional concurrent demand.
        extra_internal=sum(
            1 for x in rows if x['pending_steps'] and not x['running_tasks'])
        required=project_seats+len(tasks)+extra_internal
        shortfall=max(0,required-total)
        proposals=[]
        for row in rows:
            if not row['demand_slots']:
                continue
            name=row['scope']
            if row['pending_steps'] and not row['running_tasks'] and row['free_named_staff']==0:
                proposals.append({
                    'scope':name,'kind':'enroll_or_reassign_candidate',
                    'reason':'no_free_named_department_worker',
                    'recommended_skill':PREFERRED_SKILL[name],
                    'minimum_people':1,'requires_executive_approval':True})
            if row['uncovered_days'] and row['free_named_staff']:
                proposals.append({
                    'scope':name,'kind':'review_leave_or_shift_schedule',
                    'reason':'workdays_without_eligible_free_workers',
                    'days_affected':row['uncovered_days'],
                    'requires_executive_approval':True})
        if shortfall:
            proposals.insert(0,{
                'scope':'ingen','kind':'review_recruitment',
                'reason':'simultaneous_company_seats_exceed_headcount',
                'minimum_people':shortfall,'requires_executive_approval':True})
        visible=[r for r in rows if scope is None or r['scope']==scope]
        return {
            'date':now,'horizon_days':horizon,'scope_filter':scope,
            'basis':'current_project_and_department_plan_snapshot',
            'assumptions':[
                'already_running_projects_and_desk_tasks_remain_active',
                'one_additional_desk_seat_per_department_with_unstarted_plan_steps',
                'weekends_and_approved_future_leave_only;future_fatigue_not_simulated',
                'no_future_hires_project_completion_or_new_plans_assumed',
                'anonymous_project_slots_are_preserved'],
            'company':{
                'employee_slots':total,'active_project_slots':project_seats,
                'active_desk_slots':len(tasks),
                'additional_pending_desk_slots':extra_internal,
                'estimated_simultaneous_required_slots':required,
                'estimated_additional_people':shortfall,
                'current_free_slots':capacity['free_slots']},
            'departments':visible,
            'proposals':[p for p in proposals if scope is None or p['scope'] in (scope,'ingen')],
            'external_work_executed':False,'action_executed':False,'api_calls':0}

    def proposal_history(self,limit=30):
        self.g.context()
        if type(limit) is not int or not 1<=limit<=100:
            raise ValueError('件数は1～100の整数です。')
        import json
        return [{'date':r['game_date'],**json.loads(r['payload_json'])}
                for r in self.m.conn.execute("""SELECT game_date,payload_json
                FROM events WHERE world_id=?
                AND event_type='staff_demand_proposal_recorded'
                ORDER BY id DESC LIMIT ?""",(self.m.world_id,limit))]

    def record_proposal(self,horizon=7,scope=None):
        """Explicit executive action records advice, never carries it out."""
        with self.m.transaction():
            report=self.analyze(horizon,scope)
            if not report['proposals']:
                return {'status':'no_recommendations','report':report,
                        'action_executed':False,'api_calls':0}
            payload={'horizon_days':horizon,'scope_filter':scope,
                     'proposals':report['proposals'],'company':report['company'],
                     'external_work_executed':False,
                     'action_executed':False,'api_calls':0}
            # Avoid duplicate recommendations on the same day with unchanged
            # inputs; a new estimate on a later day can still be recorded.
            history=self.proposal_history(100)
            if history and history[0]['date']==report['date'] and all(
                    history[0][key]==payload[key]
                    for key in ('horizon_days','scope_filter','proposals','company')):
                return {'status':'unchanged','date':report['date'],
                        'proposals':report['proposals'],
                        'action_executed':False,'api_calls':0}
            self.m.event(report['date'],'staff_demand_proposal_recorded',payload)
            return {'status':'recorded','date':report['date'],
                    'proposals':report['proposals'],
                    'action_executed':False,'api_calls':0}
