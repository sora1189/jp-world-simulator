"""07-07: shared headcount capacity and named staffing for real projects.

The existing research/construction staffing count remains authoritative.
Registered 07-06 employees can occupy named project seats when available;
unfilled seats remain anonymous legacy staffing slots. No hiring, purchasing,
project start or automatic funding occurs here.
"""
from .staff_operations import PREFERRED_SKILL
from datetime import date, timedelta


def _exists(m, table):
    return m.conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table,)).fetchone() is not None


def _assignment_table(m):
    m.conn.execute("""CREATE TABLE IF NOT EXISTS project_named_staff (
        world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
        person_id TEXT NOT NULL,
        project_id TEXT NOT NULL,
        scope TEXT NOT NULL,
        assigned_date TEXT NOT NULL,
        PRIMARY KEY(world_id,person_id)
    )""")


def assignments(m):
    if not _exists(m,'project_named_staff'):
        return []
    return [dict(r) for r in m.conn.execute(
        """SELECT person_id,project_id,scope,assigned_date
        FROM project_named_staff WHERE world_id=? ORDER BY project_id,person_id""",
        (m.world_id,))]


def active_desk(m):
    if not _exists(m,'internal_staff_tasks'):
        return set()
    return {r['person_id'] for r in m.conn.execute(
        """SELECT person_id FROM internal_staff_tasks
        WHERE world_id=? AND status='running'""",(m.world_id,))}


def available_slots(m, entities):
    """Company employee capacity minus active projects and desk tasks."""
    company=entities['ingen']['state']
    allocated=m.allocated(entities)
    return max(0,company['staff_count']-1-allocated-len(active_desk(m)))


def reserve(m, project_id, kind, staff, entities, day):
    """Run inside the project start transaction, after normal validation."""
    if available_slots(m,entities) < staff:
        raise ValueError('Not enough unassigned staff across projects and internal work')
    # A project is still allowed to use existing aggregate/anonymous employees.
    # Only explicitly enrolled people can become named project staff.
    if not _exists(m,'internal_staff_members'):
        return []
    scope='dept_research' if kind=='research' else 'dept_construction'
    preferred=PREFERRED_SKILL[scope]
    desk=active_desk(m)
    # Keep the original owner's place reserved for returning from a
    # temporary internal handoff; project staffing cannot silently take
    # that person while the substitute is completing their document task.
    if _exists(m,'staff_task_owners') and _exists(m,'internal_staff_tasks'):
        desk |= {row['owner_id'] for row in m.conn.execute(
            """SELECT o.owner_id FROM staff_task_owners o
            JOIN internal_staff_tasks t
            ON o.world_id=t.world_id AND o.plan_id=t.plan_id
            AND o.step_id=t.step_id
            WHERE o.world_id=? AND t.status='running'""",
            (m.world_id,))}
    assigned={r['person_id'] for r in assignments(m)}
    members=[dict(row) for row in m.conn.execute(
        """SELECT person_id,skill,level FROM internal_staff_members
        WHERE world_id=? AND scope=?""",(m.world_id,scope))]
    roster=[]
    from .staff_wellbeing import StaffWellbeing
    # A new named project assignment must be able to work on its first
    # actual simulation day; otherwise use another registered worker
    # or preserve the original anonymous headcount slots.
    wellbeing=StaffWellbeing(type('WorldGateway', (), {'m':m})())
    start_day=(date.fromisoformat(day)+timedelta(days=1)).isoformat()
    for member in members:
        pid=member['person_id']
        if pid in assigned or pid in desk:
            continue
        if not wellbeing.status_for(pid,start_day)['can_work']:
            continue
        person=entities.get(pid)
        if not person or person['entity_type']!='person':
            continue
        state=person['state']
        if (state.get('employment')!='active' or state.get('alive') is not True
                or state.get('organization_id')!='ingen'):
            continue
        # A registered head moved to another division cannot be drafted.
        if any(e['entity_type']=='organization'
               and e['definition'].get('parent_id')=='ingen'
               and e['entity_id']!=scope
               and e['state'].get('head_id')==pid for e in entities.values()):
            continue
        roster.append(member)
    roster.sort(key=lambda m:(m['skill']!=preferred,-m['level'],m['person_id']))
    selected=roster[:staff]
    if not selected:
        return []
    _assignment_table(m)
    for member in selected:
        m.conn.execute("""INSERT INTO project_named_staff
            (world_id,person_id,project_id,scope,assigned_date)
            VALUES(?,?,?,?,?)""",(m.world_id,member['person_id'],project_id,scope,day))
    m.event(day,'project_named_staff_reserved',{
        'project_id':project_id,'scope':scope,
        'person_ids':[p['person_id'] for p in selected],
        'anonymous_slots':staff-len(selected),
        'action_executed':False,
    })
    return [p['person_id'] for p in selected]


def release(m, project_id, day):
    members=[a['person_id'] for a in assignments(m) if a['project_id']==project_id]
    if members:
        m.conn.execute("""DELETE FROM project_named_staff
            WHERE world_id=? AND project_id=?""",(m.world_id,project_id))
        m.event(day,'project_named_staff_released',{
            'project_id':project_id,'person_ids':members,
            'reason':'project_completed','action_executed':False})
    return members


def bonus(m, project_id, day=None):
    """Small game-balance bonus: qualified named worker +1 every 3rd day.

    A completed project gets no extra work; salary/costs follow normal actual
    calendar days. No bonus unless actively assigned registered staff has
    matching skill and level >=4.
    """
    records=[x for x in assignments(m) if x['project_id']==project_id]
    if not records or not _exists(m,'internal_staff_members'):
        return False
    for record in records:
        row=m.conn.execute("""SELECT skill,level FROM internal_staff_members
            WHERE world_id=? AND person_id=? AND scope=?""",
            (m.world_id,record['person_id'],record['scope'])).fetchone()
        if row and row['skill']==PREFERRED_SKILL[record['scope']] and row['level']>=4:
            if day is not None:
                from .staff_wellbeing import StaffWellbeing
                wellbeing=StaffWellbeing(type('WorldGateway', (), {'m':m})())
                if not wellbeing.status_for(record['person_id'],day)['can_work']:
                    continue
            return True
    return False


def project_report(gateway, project_id=None):
    g=gateway
    g.context()
    if project_id is not None and (type(project_id) is not str or not project_id):
        raise ValueError('有効なプロジェクトIDを指定してください。')
    _,es=g.m.snapshot()
    records=assignments(g.m)
    result=[]
    for project in es.values():
        if project['entity_type'] not in ('research','facility'):
            continue
        if project_id is not None and project['entity_id']!=project_id:
            continue
        ps=project['state']
        staff=ps.get('assigned_staff',0) if ps.get('status') in ('running','building') else 0
        people=[r['person_id'] for r in records if r['project_id']==project['entity_id']]
        result.append({'project_id':project['entity_id'],'project_type':project['entity_type'],
                       'status':ps.get('status'),'staff_slots':staff,
                       'named_staff':people,'anonymous_slots':max(0,staff-len(people)),
                       'calendar_days':ps.get('elapsed_days',0),
                       'effective_work_units':ps.get('effective_work_units',ps.get('elapsed_days',0)),
                       'progress':ps.get('progress',0)})
    if project_id is not None and not result:
        raise ValueError('プロジェクトが存在しません。')
    return result


def capacity_report(gateway):
    """World-specific snapshot of combined project + internal desk staff slots."""
    ctx=gateway.context()
    _,es=gateway.m.snapshot()
    company=es['ingen']['state']
    total=max(0,company['staff_count']-1)
    active_projects=[
        {'project_id':e['entity_id'],'slots':e['state'].get('assigned_staff',0)}
        for e in es.values()
        if e['entity_type'] in ('research','facility')
        and e['state'].get('status') in ('running','building')
    ]
    projects=sum(p['slots'] for p in active_projects)
    internal=len(active_desk(gateway.m))
    return {'date':ctx['date'],'employee_slots':total,
            'project_slots':projects,'internal_desk_slots':internal,
            'free_slots':max(0,total-projects-internal),
            'overallocated':projects+internal>total,
            'named_project_staff':assignments(gateway.m),
            'projects':sorted(active_projects,key=lambda p:p['project_id']),
            'action_executed':False,'api_calls':0}
