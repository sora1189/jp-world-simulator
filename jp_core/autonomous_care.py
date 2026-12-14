"""08-14: daily delegated husbandry with paid stock and finite staff capacity.
No purchases, medical interventions, or clinical record changes are implicit.
"""
import json
from .reproduction import visible
from .dinosaur_biology import PROFILES, DEFAULT_PROFILE
from .dinosaur_care import DIETS
from .park_operations import SITE_IDS, CATEGORIES
from .project_staffing import assignments, active_desk, available_slots
from .staff_wellbeing import StaffWellbeing

DAILY_ANIMALS_PER_WORKER = 4


def _exists(m, name):
    return m.conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _employee(es, pid):
    p = es.get(pid, {})
    s = p.get('state', {})
    return (pid != 'player' and p.get('entity_type') == 'person'
            and s.get('alive') is True and s.get('employment') == 'active'
            and s.get('organization_id') == 'ingen')


def _roster(m):
    if not _exists(m, 'care_staff_sites') or not _exists(m, 'internal_staff_members'):
        return []
    return [dict(r) for r in m.conn.execute(
        """SELECT c.person_id,c.site_id FROM care_staff_sites c
           JOIN internal_staff_members s ON s.world_id=c.world_id AND s.person_id=c.person_id
           WHERE c.world_id=? AND s.scope='dept_care' AND s.skill='operations'
           ORDER BY c.person_id""", (m.world_id,))]


def _department_ready(es):
    dept = es.get('dept_care', {}).get('state', {})
    return (es['ingen']['state'].get('active') is True and dept.get('status') == 'active'
            and _employee(es, dept.get('head_id')))


def assign_site(g, person_id, site_id):
    if type(person_id) is not str or not person_id or site_id not in SITE_IDS:
        raise ValueError('職員IDとnublarまたはsornaを指定してください。')
    m = g.m
    with m.transaction():
        day = g.context()['date']
        _, es = m.snapshot()
        if not _department_ready(es) or not _employee(es, person_id):
            raise ValueError('稼働中の飼育部門と現役社員が必要です。')
        if es[site_id]['state'].get('land_rights') not in ('owned','leased'):
            raise ValueError('土地使用権が必要です。')
        member = (_exists(m,'internal_staff_members') and m.conn.execute(
            """SELECT 1 FROM internal_staff_members WHERE world_id=? AND person_id=?
               AND scope='dept_care' AND skill='operations'""", (m.world_id,person_id)).fetchone())
        if not member:
            raise ValueError('飼育部門のoperations職員として先に配属してください。')
        m.conn.execute("""CREATE TABLE IF NOT EXISTS care_staff_sites(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL, site_id TEXT NOT NULL,
            PRIMARY KEY(world_id,person_id))""")
        old = m.conn.execute("SELECT site_id FROM care_staff_sites WHERE world_id=? AND person_id=?",
                             (m.world_id,person_id)).fetchone()
        if old and old['site_id']==site_id:
            return {'status':'unchanged','action_executed':False}
        m.conn.execute("""INSERT INTO care_staff_sites VALUES(?,?,?)
            ON CONFLICT(world_id,person_id) DO UPDATE SET site_id=excluded.site_id""",
            (m.world_id,person_id,site_id))
        m.event(day,'care_staff_site_assigned',{'person_id':person_id,'site_id':site_id})
        return {'status':'assigned','action_executed':True}


def _ration(animal):
    _, adult, ration = PROFILES.get(animal['definition'].get('species_id'),DEFAULT_PROFILE)
    growth = animal['state'].get('growth_units',0)
    return max(1, ration*(adult+min(adult,growth))//(2*adult))


def _housing_ok(animal, es):
    s = animal['state']
    site = s.get('site_id')
    facility = es.get(s.get('location_id'),{})
    role = CATEGORIES.get(facility.get('entity_id'),facility.get('definition',{}).get('park_role'))
    expected = {'lab_quarantine':'lab','paddock':'enclosure'}.get(s.get('housing'))
    return (site in SITE_IDS and es[site]['state'].get('land_rights') in ('owned','leased')
            and facility.get('entity_type')=='facility' and expected is not None and role==expected
            and facility['state'].get('status')=='active'
            and facility['definition'].get('location_id')==site
            and (expected!='enclosure' or (s.get('environment_ok') is True
                 and s.get('enclosure_placement_authorized') is True)))


def daily_care(m, day, previously_busy=()):
    """Run after biology and other work, inside the daily transaction.
    Today's rations are available to tomorrow's biology tick.
    """
    _, es = m.snapshot()
    animals = [e for e in es.values() if e['entity_type']=='dinosaur'
               and e['state'].get('alive') is True and visible(e)]
    if not animals:
        return
    if m.conn.execute("""SELECT 1 FROM events WHERE world_id=? AND game_date=?
        AND event_type='animal_care_daily'""",(m.world_id,day)).fetchone():
        return
    busy = set(previously_busy) | active_desk(m) | {r['person_id'] for r in assignments(m)}
    # Desk tasks started, progressed or completed today still occupy their worker.
    for r in m.conn.execute("""SELECT payload_json FROM events WHERE world_id=? AND game_date=?
        AND event_type IN ('internal_staff_task_started','internal_staff_task_progressed',
                           'internal_staff_task_completed')""",(m.world_id,day)):
        busy.add(json.loads(r['payload_json']).get('person_id'))
    wellbeing = StaffWellbeing(type('WorldGateway',(),{'m':m})())
    from .veterinary import vets
    vet_ids={v['person_id'] for v in vets(m)}
    staff = []
    if _department_ready(es):
        for member in _roster(m):
            pid = member['person_id']
            if (_employee(es,pid) and pid not in vet_ids and pid not in busy and wellbeing.status_for(pid,day)['can_work']
                and not any(e['entity_type']=='organization' and e['entity_id']!='dept_care'
                    and e['definition'].get('parent_id')=='ingen'
                    and e['state'].get('head_id')==pid for e in es.values())):
                staff.append({**member,'remaining':DAILY_ANIMALS_PER_WORKER})
    staff = staff[:available_slots(m,es)]
    has_stock = _exists(m,'dinosaur_feed_stocks')
    has_log = _exists(m,'dinosaur_feed_log')
    if has_stock and not has_log:
        raise ValueError('Feed stock exists without feed ledger')
    stock = {(r['site_id'],r['feed_type']):r['quantity'] for r in m.conn.execute(
        "SELECT * FROM dinosaur_feed_stocks WHERE world_id=?",(m.world_id,))} if has_stock else {}
    fed_today = {r['dinosaur_id']:r['units'] for r in m.conn.execute(
        """SELECT dinosaur_id,SUM(quantity) AS units FROM dinosaur_feed_log
           WHERE world_id=? AND game_date=? GROUP BY dinosaur_id""",(m.world_id,day))} if has_log else {}
    results = []
    worked = set()
    # Lowest condition and highest hunger first; stable ID breaks ties.
    animals.sort(key=lambda e:(e['state'].get('physical_condition',100),
                               -e['state'].get('hunger',0),e['entity_id']))
    for e in animals:
        s = e['state']
        aid = e['entity_id']
        site = s.get('site_id')
        feed_type = DIETS.get(e['definition'].get('species_id'))
        needed = max(0,_ration(e)-fed_today.get(aid,0))
        item = {'dinosaur_id':aid,'site_id':site,'feed_type':feed_type,
                'required_units':_ration(e),'already_fed':fed_today.get(aid,0),
                'issued_units':0,'remaining_need':needed,'person_id':None,
                'physical_condition':s.get('physical_condition'),
                'veterinary_review_requested':False}
        worker = next((w for w in staff if w['site_id']==site and w['remaining']>0),None)
        if not _housing_ok(e,es):
            item['status']='housing_unavailable'
        elif not worker:
            item['status']='staff_unavailable'
        else:
            pid=worker['person_id']
            worker['remaining']-=1
            worked.add(pid)
            item['person_id']=pid
            item['veterinary_review_requested']=bool(s.get('physical_condition',100)<65
                or s.get('health') in ('critical','needs_care'))
            qty = min(needed,stock.get((site,feed_type),0)) if feed_type else 0
            if qty:
                cursor=m.conn.execute("""UPDATE dinosaur_feed_stocks SET quantity=quantity-?
                    WHERE world_id=? AND site_id=? AND feed_type=? AND quantity>=?""",
                    (qty,m.world_id,site,feed_type,qty))
                if cursor.rowcount!=1:
                    raise ValueError('Feed stock changed unexpectedly')
                m.conn.execute("""INSERT INTO dinosaur_feed_log
                    (world_id,dinosaur_id,site_id,feed_type,quantity,caretaker_id,game_date,evidence)
                    VALUES(?,?,?,?,?,?,?,?)""",
                    (m.world_id,aid,site,feed_type,qty,pid,day,'daily delegated husbandry'))
                stock[(site,feed_type)]-=qty
                m.event(day,'dinosaur_feeding_recorded',{'dinosaur_id':aid,'site_id':site,
                    'feed_type':feed_type,'units':qty,'caretaker_id':pid,
                    'evidence':'daily delegated husbandry','stock_consumed':True,
                    'health_changed':False,'action_executed':True,'automatic':True,'api_calls':0})
            item['issued_units']=qty
            item['remaining_need']=needed-qty
            item['status']='fed' if qty and qty==needed else (
                'partial_feed' if qty else 'already_fed' if needed==0 else 'stock_unavailable')
        results.append(item)
    for pid in sorted(worked):
        wellbeing.reconcile_reassignment(pid,day,True)
    m.event(day,'animal_care_daily',{'animals':results,'workers':sorted(worked),
        'department_ready':_department_ready(es),'automatic_purchase':False,
        'treatment_performed':False,'api_calls':0})


def report(g):
    day=g.context()['date']
    m=g.m
    row=m.conn.execute("""SELECT game_date,payload_json FROM events WHERE world_id=?
        AND event_type='animal_care_daily' ORDER BY id DESC LIMIT 1""",(m.world_id,)).fetchone()
    return {'date':day,'roster':_roster(m),'latest_date':row['game_date'] if row else None,
            'latest':json.loads(row['payload_json']) if row else None,
            'read_only':True,'api_calls':0}
