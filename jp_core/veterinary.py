"""08-16: fictional game veterinary care and mortality.
Generic medical supply units, not real drugs or clinical protocols.
"""
import json
from .reproduction import visible
from .autonomous_care import _exists, _employee, _department_ready, _housing_ok
from .park_operations import SITE_IDS
from .project_staffing import assignments, active_desk, available_slots
from .staff_wellbeing import StaffWellbeing

# Fictional maximum ages in game days, not scientific lifespan estimates.
LIFESPAN = {k: years*365 for k, years in {
    'velociraptor':15,'tyrannosaurus':30,'dilophosaurus':20,
    'baryonyx':25,'metriacanthosaurus':25,'proceratosaurus':15,
    'herrerasaurus':15,'segisaurus':10,'brachiosaurus':60,
    'triceratops':35,'gallimimus':20,'parasaurolophus':25,'stegosaurus':35}.items()}
VET_CAPACITY=3


def vets(m):
    if not _exists(m,'veterinary_staff') or not _exists(m,'internal_staff_members'):
        return []
    return [dict(r) for r in m.conn.execute("""SELECT v.person_id,v.site_id
        FROM veterinary_staff v JOIN internal_staff_members s
        ON v.world_id=s.world_id AND v.person_id=s.person_id
        WHERE v.world_id=? AND s.scope='dept_care' AND s.skill='operations'
        ORDER BY v.person_id""",(m.world_id,))]


def assign_vet(g,pid,site):
    if type(pid) is not str or not pid or site not in SITE_IDS:
        raise ValueError('職員IDと島を指定してください。')
    m=g.m
    with m.transaction():
        day=g.context()['date']
        _,es=m.snapshot()
        if not _department_ready(es) or not _employee(es,pid):
            raise ValueError('稼働中の飼育部門と現役職員が必要です。')
        if es[site]['state'].get('land_rights') not in ('owned','leased'):
            raise ValueError('土地使用権が必要です。')
        if not _exists(m,'internal_staff_members') or not m.conn.execute(
                """SELECT 1 FROM internal_staff_members WHERE world_id=? AND person_id=?
                   AND scope='dept_care' AND skill='operations'""",(m.world_id,pid)).fetchone():
            raise ValueError('飼育部門への配属が必要です。')
        m.conn.execute("""CREATE TABLE IF NOT EXISTS veterinary_staff(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            person_id TEXT NOT NULL, site_id TEXT NOT NULL,
            PRIMARY KEY(world_id,person_id))""")
        old=m.conn.execute("SELECT site_id FROM veterinary_staff WHERE world_id=? AND person_id=?",
                           (m.world_id,pid)).fetchone()
        if old and old['site_id']==site:
            return {'status':'unchanged'}
        m.conn.execute("""INSERT INTO veterinary_staff VALUES(?,?,?)
            ON CONFLICT(world_id,person_id) DO UPDATE SET site_id=excluded.site_id""",
            (m.world_id,pid,site))
        m.event(day,'veterinary_staff_assigned',{'person_id':pid,'site_id':site,
            'game_role_attested_by_executive':True})
        return {'status':'assigned'}


def stock(m):
    if not _exists(m,'veterinary_stock'):
        return {}
    return {r['site_id']:r['quantity'] for r in m.conn.execute(
        "SELECT site_id,quantity FROM veterinary_stock WHERE world_id=?",(m.world_id,))}


def purchase(g,site,units,price,reference):
    if site not in SITE_IDS or type(units) is not int or not 1<=units<=100000:
        raise ValueError('島または数量が不正です。')
    if type(price) is not int or not 1<=price<=10**8:
        raise ValueError('単価が不正です。')
    if type(reference) is not str or not reference.strip() or len(reference)>80:
        raise ValueError('購入伝票番号が必要です。')
    m=g.m
    with m.transaction():
        day=g.context()['date']
        _,es=m.snapshot()
        if es[site]['state'].get('land_rights') not in ('owned','leased'):
            raise ValueError('土地使用権が必要です。')
        m.post(day,es['ingen'],-units*price,'veterinary_supply_purchase',reference,
               site_id=site,quantity=units,unit_price_cents=price)
        m.conn.execute("""CREATE TABLE IF NOT EXISTS veterinary_stock(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            site_id TEXT NOT NULL,quantity INTEGER NOT NULL CHECK(quantity>=0),
            PRIMARY KEY(world_id,site_id))""")
        m.conn.execute("""INSERT INTO veterinary_stock VALUES(?,?,?)
            ON CONFLICT(world_id,site_id) DO UPDATE SET quantity=quantity+excluded.quantity""",
            (m.world_id,site,units))
        return {'status':'purchased','quantity':stock(m)[site],'cost_cents':units*price}


def daily_veterinary(m,day,previously_busy=()):
    """Disease, examination, treatment and survival in the daily transaction."""
    _,es=m.snapshot()
    animals=[e for e in es.values() if e['entity_type']=='dinosaur' and e['state'].get('alive') is True]
    if not animals:
        return
    if m.conn.execute("""SELECT 1 FROM events WHERE world_id=? AND game_date=?
        AND event_type='veterinary_daily'""",(m.world_id,day)).fetchone():
        return
    # Only recorded hatches are authoritative counted animals. Test/import
    # entities without a hatch record cannot decrement company populations.
    registered=set()
    if _exists(m,'dinosaur_hatch_records'):
        registered={r['dinosaur_id'] for r in m.conn.execute(
            "SELECT dinosaur_id FROM dinosaur_hatch_records WHERE world_id=?",(m.world_id,))}
    busy=set(previously_busy)|active_desk(m)|{r['person_id'] for r in assignments(m)}
    for r in m.conn.execute("""SELECT payload_json FROM events WHERE world_id=? AND game_date=?
        AND event_type IN ('internal_staff_task_started','internal_staff_task_progressed',
        'internal_staff_task_completed','animal_care_daily','feed_procurement_daily')""",(m.world_id,day)):
        p=json.loads(r['payload_json'])
        busy.update(p.get('workers',[]))
        busy.add(p.get('person_id'))
        busy.add(p.get('ordered_by'))
    wellbeing=StaffWellbeing(type('WorldGateway',(),{'m':m})())
    staff=[]
    if _department_ready(es):
        for v in vets(m):
            pid=v['person_id']
            if (_employee(es,pid) and pid not in busy and wellbeing.status_for(pid,day)['can_work']
                and not any(e['entity_type']=='organization' and e['entity_id']!='dept_care'
                            and e['definition'].get('parent_id')=='ingen'
                            and e['state'].get('head_id')==pid for e in es.values())):
                staff.append({**v,'remaining':VET_CAPACITY})
    # Exclude completed non-project work from the remaining aggregate seat pool.
    nonproject_busy={p for p in busy if p and _employee(es,p)}
    staff=staff[:max(0,min(available_slots(m,es),
                          es['ingen']['state']['staff_count']-1-len(nonproject_busy)))]
    supplies=stock(m)
    results=[]
    worked=set()
    company=es['ingen']
    animals.sort(key=lambda e:(e['state'].get('physical_condition',100),e['entity_id']))
    for animal in animals:
        s=animal['state']
        aid=animal['entity_id']
        sid=animal['definition'].get('species_id')
        site=s.get('site_id')
        risk=s.get('illness_load',0)
        # Deterministic environmental disease pressure, not random infection.
        if s.get('nutrition',100)<40 or s.get('stress',0)>=75:
            risk=min(100,risk+10)
        else:
            risk=max(0,risk-3)
        if risk>=60:
            s['physical_condition']=max(0,s.get('physical_condition',100)-2)
        s['illness_load']=risk
        condition=s.get('physical_condition',100)
        item={'dinosaur_id':aid,'status':'no_review_needed','person_id':None,
              'supplies_used':0,'death_cause':None}
        review=condition<65 or risk>=40 or s.get('health') in ('critical','needs_care')
        if review and visible(animal):
            worker=next((v for v in staff if v['site_id']==site and v['remaining']>0),None)
            if not _housing_ok(animal,es):
                item['status']='housing_unavailable'
            elif not worker:
                item['status']='vet_unavailable'
            else:
                pid=worker['person_id']
                worker['remaining']-=1
                worked.add(pid)
                item['person_id']=pid
                s['last_vet_exam_date']=day
                s['health']='critical' if condition<=30 else 'needs_care'
                item['status']='examined_no_supplies'
                if supplies.get(site,0)>0:
                    cur=m.conn.execute("""UPDATE veterinary_stock SET quantity=quantity-1
                        WHERE world_id=? AND site_id=? AND quantity>=1""",(m.world_id,site))
                    if cur.rowcount!=1:
                        raise ValueError('Medical stock mismatch')
                    supplies[site]-=1
                    s['illness_load']=max(0,risk-20)
                    s['physical_condition']=min(100,condition+8)
                    s['health']=('critical' if s['physical_condition']<=30 else
                        'stable' if s['physical_condition']>=65 and s['illness_load']<40 else 'needs_care')
                    s['last_treatment_date']=day
                    item.update(status='treated',supplies_used=1)
                    m.event(day,'dinosaur_treatment_simulated',{'dinosaur_id':aid,
                        'person_id':pid,'site_id':site,'supplies_used':1,'game_model':True})
        s['zero_condition_days']=s.get('zero_condition_days',0)+1 if s.get('physical_condition',100)==0 else 0
        cause=('age_limit' if s.get('age_days',0)>=LIFESPAN.get(sid,25*365) else
               'prolonged_zero_condition' if s['zero_condition_days']>=3 else None)
        if cause and (aid in registered or (s.get('origin')=='natural' and visible(animal))):
            species=es.get(sid)
            if (not species or species['entity_type']!='species'
                or type(species['state'].get('population')) is not int
                or species['state']['population']<=0
                or type(company['state'].get('dinosaur_count')) is not int
                or company['state']['dinosaur_count']<=0):
                raise ValueError('死亡処理の個体数台帳が不正です。')
            species['state']['population']-=1
            company['state']['dinosaur_count']-=1
            m.save(species)
            m.save(company)
            s.update(alive=False,health='deceased',death_date=day,death_cause=cause)
            item.update(status='deceased',death_cause=cause)
            m.event(day,'dinosaur_death_simulated',{'dinosaur_id':aid,'species_id':sid,
                'cause':cause,'game_model':True})
        elif cause and s.get('origin')=='natural' and not visible(animal):
            s.update(alive=False,health='deceased',death_date=day,death_cause=cause)
        elif cause:
            item['mortality_blocker']='unregistered_hatch'
        m.save(animal)
        if visible(animal):
            results.append(item)
    for pid in sorted(worked):
        wellbeing.reconcile_reassignment(pid,day,True)
    if not results:
        return
    m.event(day,'veterinary_daily',{'animals':results,'workers':sorted(worked),
        'game_model':True,'automatic_purchase':False,'api_calls':0})


def report(g):
    day=g.context()['date']
    m=g.m
    row=m.conn.execute("""SELECT payload_json FROM events WHERE world_id=?
        AND event_type='veterinary_daily' ORDER BY id DESC LIMIT 1""",(m.world_id,)).fetchone()
    return {'date':day,'vets':vets(m),'stock':stock(m),
            'latest':json.loads(row['payload_json']) if row else None,
            'game_model':True,'read_only':True}
