"""08-15: budgeted feed procurement with paid orders and delayed delivery.
Prices, lead times and stock coverage are explicit game settings.
"""
import json
from .reproduction import visible
from datetime import date, timedelta
from .autonomous_care import _exists, _employee, _ration
from .dinosaur_care import DinosaurCare, DIETS, FEED_TYPES
from .park_operations import SITE_IDS
from .project_staffing import assignments, active_desk, available_slots
from .staff_wellbeing import StaffWellbeing


def policies(m):
    if not _exists(m,'feed_procurement_policies'):
        return []
    return [dict(r) for r in m.conn.execute(
        "SELECT * FROM feed_procurement_policies WHERE world_id=? ORDER BY site_id,feed_type",
        (m.world_id,))]


def orders(m):
    if not _exists(m,'feed_procurement_orders'):
        return []
    return [dict(r) for r in m.conn.execute(
        "SELECT * FROM feed_procurement_orders WHERE world_id=? ORDER BY order_id",
        (m.world_id,))]


def configure(g, site, feed_type, coverage_days, unit_price, budget, lead_days):
    if site not in SITE_IDS or feed_type not in FEED_TYPES:
        raise ValueError('島または餌種が不正です。')
    for value,lo,hi in ((coverage_days,1,365),(unit_price,1,10**8),
                        (budget,0,10**14),(lead_days,1,30)):
        if type(value) is not int or not lo<=value<=hi:
            raise ValueError('調達設定の数値範囲が不正です。')
    m=g.m
    with m.transaction():
        day=g.context()['date']
        _,es=m.snapshot()
        if es[site]['state'].get('land_rights') not in ('owned','leased'):
            raise ValueError('土地使用権が必要です。')
        m.conn.execute("""CREATE TABLE IF NOT EXISTS feed_procurement_policies(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            site_id TEXT NOT NULL, feed_type TEXT NOT NULL,
            coverage_days INTEGER NOT NULL, unit_price INTEGER NOT NULL,
            remaining_budget INTEGER NOT NULL, lead_days INTEGER NOT NULL,
            PRIMARY KEY(world_id,site_id,feed_type))""")
        m.conn.execute("""CREATE TABLE IF NOT EXISTS feed_procurement_orders(
            order_id INTEGER PRIMARY KEY AUTOINCREMENT,
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            site_id TEXT NOT NULL, feed_type TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity>0), cost INTEGER NOT NULL,
            ordered_date TEXT NOT NULL, due_date TEXT NOT NULL,
            delivered_date TEXT, person_id TEXT NOT NULL)""")
        m.conn.execute("""INSERT INTO feed_procurement_policies VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(world_id,site_id,feed_type) DO UPDATE SET
            coverage_days=excluded.coverage_days,unit_price=excluded.unit_price,
            remaining_budget=excluded.remaining_budget,lead_days=excluded.lead_days""",
            (m.world_id,site,feed_type,coverage_days,unit_price,budget,lead_days))
        m.event(day,'feed_procurement_authorized',{'site_id':site,'feed_type':feed_type,
            'coverage_days':coverage_days,'unit_price_cents':unit_price,
            'remaining_budget_cents':budget,'lead_days':lead_days})
        return {'status':'configured','remaining_budget_cents':budget}


def daily_procurement(m, day, previously_busy=()):
    """Paid supplier orders, then later delivery; no implicit credit or budget reset."""
    rules=policies(m)
    if not rules:
        return
    if m.conn.execute("""SELECT 1 FROM events WHERE world_id=? AND game_date=?
        AND event_type='feed_procurement_daily'""",(m.world_id,day)).fetchone():
        return
    _,es=m.snapshot()
    # Deliver already paid orders independently of new purchasing approval.
    # Loss of land rights blocks delivery, retaining the paid pending order.
    gateway=type('WorldGateway',(),{'m':m})()
    care=DinosaurCare(gateway)
    pending=orders(m)
    delivered=[]
    for order in pending:
        site=order['site_id']
        if (order['delivered_date'] is not None or order['due_date']>day
            or es[site]['state'].get('land_rights') not in ('owned','leased')):
            continue
        care._tables()
        m.conn.execute("""INSERT INTO dinosaur_feed_stocks VALUES(?,?,?,?)
            ON CONFLICT(world_id,site_id,feed_type) DO UPDATE SET
            quantity=quantity+excluded.quantity""",
            (m.world_id,site,order['feed_type'],order['quantity']))
        m.conn.execute("""UPDATE feed_procurement_orders SET delivered_date=?
            WHERE world_id=? AND order_id=?""",(day,m.world_id,order['order_id']))
        delivered.append(order['order_id'])
        m.event(day,'feed_order_delivered',{'order_id':order['order_id'],
            'site_id':site,'feed_type':order['feed_type'],'quantity':order['quantity']})
    pending=[o for o in orders(m) if o['delivered_date'] is None]
    demand={}
    for e in es.values():
        if e['entity_type']=='dinosaur' and e['state'].get('alive') is True and visible(e):
            key=(e['state'].get('site_id'),DIETS.get(e['definition'].get('species_id')))
            demand[key]=demand.get(key,0)+_ration(e)
    stocks={(r['site_id'],r['feed_type']):r['quantity'] for r in care._stocks()}
    incoming={}
    for o in pending:
        key=(o['site_id'],o['feed_type'])
        incoming[key]=incoming.get(key,0)+o['quantity']
    logistics=es.get('dept_logistics',{}).get('state',{})
    pid=logistics.get('head_id')
    busy=set(previously_busy)|active_desk(m)|{x['person_id'] for x in assignments(m)}
    for r in m.conn.execute("""SELECT payload_json FROM events WHERE world_id=? AND game_date=?
        AND event_type IN ('internal_staff_task_started','internal_staff_task_progressed',
                           'internal_staff_task_completed','animal_care_daily')""",(m.world_id,day)):
        p=json.loads(r['payload_json'])
        busy.add(p.get('person_id'))
        busy.update(p.get('workers',[]))
    wellbeing=StaffWellbeing(gateway)
    ready=(es['ingen']['state'].get('active') is True and logistics.get('status')=='active'
           and _employee(es,pid) and pid not in busy
           and not any(e['entity_type']=='organization' and e['entity_id']!='dept_logistics'
                       and e['definition'].get('parent_id')=='ingen'
                       and e['state'].get('head_id')==pid for e in es.values())
           and available_slots(m,es)>0 and wellbeing.status_for(pid,day)['can_work'])
    results=[]
    # One order per logistics head per game day; greatest uncovered days first.
    def priority(rule):
        key=(rule['site_id'],rule['feed_type'])
        d=demand.get(key,0)
        return ((stocks.get(key,0)+incoming.get(key,0))/d if d else float('inf'),key)
    placed=False
    company=es['ingen']
    for rule in sorted(rules,key=priority):
        site,ft=rule['site_id'],rule['feed_type']
        key=(site,ft)
        daily=demand.get(key,0)
        target=daily*rule['coverage_days']
        on_hand=stocks.get(key,0)
        transit=incoming.get(key,0)
        shortage=max(0,target-on_hand-transit)
        price=rule['unit_price']
        qty=min(shortage,rule['remaining_budget']//price,company['state']['cash_cents']//price,100000)
        item={'site_id':site,'feed_type':ft,'daily_demand':daily,'stock':on_hand,
              'in_transit':transit,'target':target,'ordered_units':0,'cost_cents':0}
        if not shortage:
            item['status']='covered'
        elif es[site]['state'].get('land_rights') not in ('owned','leased'):
            item['status']='land_rights_missing'
        elif not ready or placed:
            item['status']='logistics_unavailable'
        elif not qty:
            item['status']='budget_or_cash_insufficient'
        else:
            cost=qty*price
            due=(date.fromisoformat(day)+timedelta(days=rule['lead_days'])).isoformat()
            cursor=m.conn.execute("""INSERT INTO feed_procurement_orders
                (world_id,site_id,feed_type,quantity,cost,ordered_date,due_date,person_id)
                VALUES(?,?,?,?,?,?,?,?)""",(m.world_id,site,ft,qty,cost,day,due,pid))
            oid=cursor.lastrowid
            # Shared finance ledger; same connection and enclosing day transaction.
            from .management import Management
            Management(m.store,m.world_id).post(day,company,-cost,'animal_feed_order',
                'auto-feed-order-'+str(oid),site_id=site,resource=ft,quantity=qty,
                unit_price_cents=price)
            m.conn.execute("""UPDATE feed_procurement_policies
                SET remaining_budget=remaining_budget-? WHERE world_id=? AND site_id=? AND feed_type=?""",
                (cost,m.world_id,site,ft))
            item.update(status='ordered',ordered_units=qty,cost_cents=cost,order_id=oid,due_date=due)
            placed=True
            wellbeing.reconcile_reassignment(pid,day,True)
        results.append(item)
    m.event(day,'feed_procurement_daily',{'results':results,'delivered_order_ids':delivered,
        'ordered_by':pid if placed else None,'api_calls':0})


def report(g):
    day=g.context()['date']
    m=g.m
    row=m.conn.execute("""SELECT game_date,payload_json FROM events WHERE world_id=?
        AND event_type='feed_procurement_daily' ORDER BY id DESC LIMIT 1""",(m.world_id,)).fetchone()
    return {'date':day,'policies':policies(m),'orders':orders(m),
            'latest':json.loads(row['payload_json']) if row else None,
            'read_only':True,'api_calls':0}
