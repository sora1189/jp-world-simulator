"""08-27: read-only overdue and stalled dinosaur care case audit.

Uses actual world-specific case, plan, work report and observation records.
This dashboard never creates tasks, treats animals, spends funds or claims
that an unobserved dinosaur is known to the management team.
"""
from datetime import date
from .dinosaur_care_cases import _rows
from .dinosaur_care_workplans import _plans
from .dinosaur_care_followup import _reports,_latest,_evaluate
from .reproduction import visible

PRIORITIES={'urgent_review':0,'review':1}


def audit(gateway,stale_days=7):
    if type(stale_days) is not int or not 0<=stale_days<=365:
        raise ValueError('停滞判定日数は0～365の整数です。')
    day=gateway.context()['date']
    today=date.fromisoformat(day)
    m=gateway.m
    _,entities=m.snapshot()
    plans=_plans(m)
    reports=_reports(m)
    items=[]
    for case in _rows(m):
        animal=entities.get(case['dinosaur_id'])
        if (not animal or animal['entity_type']!='dinosaur'
            or not visible(animal)):
            continue
        cid=case['case_id']
        plan=plans.get(cid)
        work=reports.get(cid)
        observation=_latest(m,case['dinosaur_id'],day)
        phase,blockers,ready=_evaluate(case,work,observation)
        closed=case['status']=='resolved'
        opened_age=max(0,(today-date.fromisoformat(case['opened_date'])).days)
        last_activity=max(x for x in (
            case['opened_date'],case['updated_date'],
            work['reported_date'] if work else case['opened_date'],
            observation['date'] if observation and
                observation['date']>=case['opened_date'] else case['opened_date']))
        inactive_days=max(0,(today-date.fromisoformat(last_activity)).days)
        past_due=bool(plan and plan['due_date']<day and not closed)
        issues=[]
        if not closed:
            if case['status']=='open':
                issues.append('unassigned_case')
            if not plan:
                issues.append('workplan_missing')
            elif past_due:
                issues.append('deadline_overdue')
            if not work:
                issues.append('work_report_missing')
            if 'new_observation_missing' in blockers and work:
                issues.append('followup_observation_missing')
            if 'abnormal_observation_persists' in blockers:
                issues.append('abnormal_observation_persists')
            if inactive_days>=stale_days:
                issues.append('stalled_case')
        priority=('closed' if closed else
                  'critical' if past_due and case['attention']=='urgent_review' else
                  'urgent' if past_due or case['attention']=='urgent_review' else
                  'review' if issues else 'monitor')
        items.append({'case_id':cid,'dinosaur_id':case['dinosaur_id'],
            'site_id':animal['state'].get('site_id'),'attention':case['attention'],
            'case_status':case['status'],'priority':priority,
            'age_days':opened_age,'inactive_days':inactive_days,
            'due_date':plan['due_date'] if plan else None,'overdue':past_due,
            'assigned_to':case['assignee_id'],'phase':phase,
            'ready_for_resolution':ready,'issues':issues})
    order={'critical':0,'urgent':1,'review':2,'monitor':3,'closed':4}
    items.sort(key=lambda x:(order[x['priority']],-x['age_days'],x['case_id']))
    return {'date':day,'stale_days':stale_days,'cases':items,
        'active_count':sum(x['case_status']!='resolved' for x in items),
        'overdue_count':sum(x['overdue'] for x in items),
        'stalled_count':sum('stalled_case' in x['issues'] for x in items),
        'critical_count':sum(x['priority']=='critical' for x in items),
        'ready_for_resolution_count':sum(x['ready_for_resolution'] for x in items),
        'read_only':True,'no_automatic_actions':True,'api_calls':0}
