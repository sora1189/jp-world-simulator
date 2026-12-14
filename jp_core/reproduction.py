"""08-17: unexpected fictional breeding and delayed discovery.
Undiscovered offspring are real simulated individuals, but not company assets
until observation. No real genetic engineering or biological protocols.
"""
import hashlib
import json
from datetime import date,timedelta

PROFILES={'velociraptor':(45,2,180),'tyrannosaurus':(90,2,365),
          'dilophosaurus':(60,2,240),'brachiosaurus':(120,2,365)}
DEFAULT=(75,2,270)


def score(*parts):
    return int.from_bytes(hashlib.sha256(json.dumps(parts,ensure_ascii=False,
        separators=(',',':')).encode()).digest()[:8],'big')%100


def founder(aid):
    return {'sex':'female','observed_sex':'female','generation':1,
            'parent_ids':[],'sex_change_trait':score(aid,'trait')<20,
            'resilience':40+score(aid,'resilience')//2,
            'discovered':True,'origin':'laboratory'}


def visible(animal):
    return animal['state'].get('discovered',True) is True


def public_state(s):
    result=dict(s)
    result.pop('sex_change_trait',None)
    result.pop('resilience',None)
    result.pop('last_clutch_date',None)
    # World truth about a hidden individual's identity is not included in reports.
    result['sex']=result.get('observed_sex','unknown')
    return result


def exists(m,name):
    return m.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone() is not None


def nests(m):
    if not exists(m,'natural_nests'):
        return []
    return [dict(r) for r in m.conn.execute(
        "SELECT * FROM natural_nests WHERE world_id=? ORDER BY nest_id",(m.world_id,))]


def _table(m):
    m.conn.execute("""CREATE TABLE IF NOT EXISTS natural_nests(
        world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
        nest_id TEXT NOT NULL, mother_id TEXT NOT NULL,father_id TEXT NOT NULL,
        species_id TEXT NOT NULL, site_id TEXT NOT NULL,facility_id TEXT NOT NULL,
        laid_date TEXT NOT NULL,due_date TEXT NOT NULL,egg_count INTEGER NOT NULL,
        status TEXT NOT NULL,discovered_date TEXT,
        PRIMARY KEY(world_id,nest_id))""")


def _eligible(e):
    s=e['state']
    return (s.get('alive') is True and s.get('housing')=='paddock'
        and s.get('life_stage')=='adult' and s.get('physical_condition',0)>=75
        and s.get('nutrition',0)>=75 and s.get('stress',100)<50
        and s.get('environment_ok') is True and 'generation' in s)


def _birth(m,day,nest,es):
    from .dinosaur_biology import initial_state
    mother=es[nest['mother_id']]['state']
    father=es[nest['father_id']]['state']
    for i in range(nest['egg_count']):
        aid=nest['nest_id']+'-'+str(i+1)
        if aid in es:
            raise ValueError('Natural offspring ID collision')
        s=initial_state(day)
        s.update(alive=True,health='unknown',location_id=nest['facility_id'],
            site_id=nest['site_id'],housing='paddock',enclosure_placement_authorized=True,
            welfare_verified=False,sex='male' if score(aid,'sex')<50 else 'female',
            observed_sex='unknown',generation=max(mother['generation'],father['generation'])+1,
            parent_ids=[nest['mother_id'],nest['father_id']],origin='natural',
            discovered=False,sex_change_trait=(mother.get('sex_change_trait',False)
                or father.get('sex_change_trait',False)) and score(aid,'trait')<50,
            resilience=(mother.get('resilience',50)+father.get('resilience',50))//2)
        definition={'species_id':nest['species_id'],'origin':'natural','nest_id':nest['nest_id']}
        m.conn.execute("""INSERT INTO entities(world_id,entity_id,entity_type,name,
            definition_json,state_json,provenance,certainty)
            VALUES(?,?,'dinosaur',?,?,?,'game-original','provisional')""",
            (m.world_id,aid,es[nest['species_id']]['name']+' / '+aid,
             json.dumps(definition,ensure_ascii=False),json.dumps(s,ensure_ascii=False)))
    m.conn.execute("UPDATE natural_nests SET status='hatched' WHERE world_id=? AND nest_id=?",
                   (m.world_id,nest['nest_id']))


def daily_reproduction(m,day):
    """World truth only. No public events until actual staff observations."""
    _,es=m.snapshot()
    animals=[e for e in es.values() if e['entity_type']=='dinosaur' and _eligible(e)]
    pending=[n for n in nests(m) if n['status']=='incubating']
    if not animals and not pending:
        return
    groups={}
    for e in animals:
        key=(e['state']['location_id'],e['definition']['species_id'])
        groups.setdefault(key,[]).append(e)
    for key,group in sorted(groups.items()):
        group.sort(key=lambda e:e['entity_id'])
        if len(group)<2:
            continue
        # Rare, deterministic daily chance; no fixed plot trigger.
        if all(e['state']['sex']=='female' for e in group):
            for e in group:
                s=e['state']
                if s.get('sex_change_trait') and score(day,e['entity_id'],'switch')==0:
                    s['sex']='male'
                    m.save(e)
                    break
        males=[e for e in group if e['state']['sex']=='male']
        if not males:
            continue
        for e in group:
            s=e['state']
            if s['sex']!='female':
                continue
            duration,count,cooldown=PROFILES.get(key[1],DEFAULT)
            last=s.get('last_clutch_date')
            if last and (date.fromisoformat(day)-date.fromisoformat(last)).days<cooldown:
                continue
            if score(day,e['entity_id'],'clutch')!=0:
                continue
            partner=males[0]
            if (partner['entity_id'] in s.get('parent_ids',[]) or
                e['entity_id'] in partner['state'].get('parent_ids',[]) or
                set(s.get('parent_ids',[])) & set(partner['state'].get('parent_ids',[]))):
                continue
            nid='natural-'+hashlib.sha256((e['entity_id']+':'+day).encode()).hexdigest()[:24]
            _table(m)
            m.conn.execute("""INSERT OR IGNORE INTO natural_nests
                VALUES(?,?,?,?,?,?,?,?,?,?, 'incubating',NULL)""",
                (m.world_id,nid,e['entity_id'],partner['entity_id'],key[1],s['site_id'],
                 key[0],day,(date.fromisoformat(day)+timedelta(days=duration)).isoformat(),count))
            s['last_clutch_date']=day
            m.save(e)
    for n in pending:
        if n['due_date']>day:
            continue
        facility=es.get(n['facility_id'],{})
        if (facility.get('state',{}).get('status')!='active' or
            es[n['site_id']]['state'].get('land_rights') not in ('owned','leased')):
            m.conn.execute("UPDATE natural_nests SET status='lost' WHERE world_id=? AND nest_id=?",
                           (m.world_id,n['nest_id']))
            continue
        _birth(m,day,n,es)


def discover(m,day):
    """Only a site actually serviced by a keeper can reveal hidden births.
    The observation chance is deterministic; no employee means no discovery.
    """
    row=m.conn.execute("""SELECT payload_json FROM events WHERE world_id=? AND game_date=?
        AND event_type='animal_care_daily' ORDER BY id DESC LIMIT 1""",(m.world_id,day)).fetchone()
    if not row:
        return
    sites={x['site_id']:x['person_id'] for x in json.loads(row['payload_json'])['animals']
           if x.get('person_id')}
    if not sites:
        return
    _,es=m.snapshot()
    for n in nests(m):
        if n['site_id'] in sites and n['discovered_date'] is None and n['status']=='incubating' and score(day,n['nest_id'],'observe')<5:
            m.conn.execute("UPDATE natural_nests SET discovered_date=? WHERE world_id=? AND nest_id=?",
                           (day,m.world_id,n['nest_id']))
            m.event(day,'unexpected_nest_discovered',{'site_id':n['site_id'],
                'facility_id':n['facility_id'],'egg_count':n['egg_count'],'person_id':sites[n['site_id']]})
    for e in es.values():
        if e['entity_type']!='dinosaur':
            continue
        s=e['state']
        aid=e['entity_id']
        site=s.get('site_id')
        if site not in sites or not s.get('alive') or score(day,aid,'observe')>=5:
            continue
        if not visible(e):
            species=es[e['definition']['species_id']]
            company=es['ingen']
            if (type(species['state'].get('population')) is not int or species['state']['population']<0
                or type(company['state'].get('dinosaur_count')) is not int or company['state']['dinosaur_count']<0):
                raise ValueError('Invalid population ledger')
            species['state']['population']+=1
            company['state']['dinosaur_count']+=1
            m.save(species)
            m.save(company)
            s['discovered']=True
            s['discovered_date']=day
            s['observed_sex']=s['sex']
            m.save(e)
            m.event(day,'unexpected_dinosaur_discovered',{'dinosaur_id':aid,'site_id':site,
                'species_id':e['definition']['species_id'],'person_id':sites[site]})
        elif 'sex' in s and s.get('observed_sex')!=s['sex']:
            s['observed_sex']=s['sex']
            m.save(e)
            m.event(day,'unexpected_sex_observed',{'dinosaur_id':aid,'site_id':site,
                'observed_sex':s['sex'],'person_id':sites[site]})


def report(g):
    day=g.context()['date']
    rows=g.m.conn.execute("""SELECT game_date,event_type,payload_json FROM events
        WHERE world_id=? AND game_date<=? AND event_type IN
        ('unexpected_nest_discovered','unexpected_dinosaur_discovered','unexpected_sex_observed')
        ORDER BY id DESC LIMIT 100""",(g.m.world_id,day))
    return {'date':day,'observations':[{'date':r['game_date'],'type':r['event_type'],
        'details':json.loads(r['payload_json'])} for r in rows],'read_only':True}


def developer_truth(g):
    _,es=g.m.snapshot()
    return {'date':g.context()['date'],'nests':nests(g.m),'animals':[
        {'id':e['entity_id'],'state':e['state']} for e in es.values() if e['entity_type']=='dinosaur'],
        'actual_living_count':sum(e['entity_type']=='dinosaur' and e['state'].get('alive') is True for e in es.values()),
        'known_living_count':es['ingen']['state']['dinosaur_count']}
