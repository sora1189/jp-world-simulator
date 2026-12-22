"""Read-only least-privilege policy based on actual appointments, not identity."""
from .reporting import render_data, inventory
from .personality import personality, PROFILES
from .goals import goal_view

DEPARTMENT_TOPICS={
    'dept_research':('research',),
    'dept_finance':('finance',),
    'dept_admin':('staff_count',),
    'dept_construction':('facility',),
    'dept_security':('facility',),
    'dept_care':(),
    'dept_logistics':('inventory',),
    'dept_control':('facility',),
    'dept_tourism':()
}

def employee_context(context,entities,speaker):
    e=entities.get(speaker)
    if not e or e['entity_type']!='person' or speaker=='player':
        raise ValueError('会話対象が存在しません。')
    state=e['state']
    if state.get('employment')!='active' or state.get('alive') is not True or state.get('organization_id')!='ingen':
        raise ValueError('現在の世界ではInGen職員として会話できません。')
    departments=[d for d in entities.values() if d['entity_type']=='organization'
                 and d['definition'].get('parent_id')=='ingen'
                 and d['state'].get('status')=='active'
                 and d['state'].get('head_id')==speaker]
    topics=set()
    for d in departments:
        topics.update(DEPARTMENT_TOPICS.get(d['entity_id'],()))
    company={'現在の日付':context['date']}
    if 'finance' in topics:
        company['財務']=render_data({k:context[k] for k in ('date','cash_cents')})
    if 'staff_count' in topics:
        company['職員数']=context['staff_count']
    if 'inventory' in topics:
        company['在庫']=inventory(context['inventory'])
    for kind,label in [('research','研究状況'),('facility','施設状況')]:
        if kind in topics:
            company[label]=render_data([x for x in context['entities'] if x['type']==kind])
    return {'speaker':e['name'],'role':'InGen職員',
            'appointments':[d['name']+' 責任者' for d in departments],
            'personality':personality(e),'company':company,
            **({'personal_goal_progress':goal_view(e,entities)} if speaker in PROFILES else {})}

def candidate_context(context,entities,speaker):
    e=entities.get(speaker)
    if not e or e['entity_type']!='person' or speaker not in PROFILES:
        raise ValueError('面談候補が存在しません。')
    state=e['state']
    if state.get('alive') is False or state.get('employment')=='active' or state.get('organization_id') is not None:
        raise ValueError('現在の状態では社外候補として面談できません。')
    if state.get('employment') not in ('unknown','unemployed',None):
        raise ValueError('雇用状態が面談に対応していません。')
    return {'speaker':e['name'],'role':'仮の採用候補（接触・生存・雇用は未確定）',
            'personality':personality(e),'game_date':context['date'],
            'mode':'hypothetical interview only; no confirmed contact or agreement'}
