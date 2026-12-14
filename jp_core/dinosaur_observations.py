"""08-22: factual daily caregiver observations and unexecuted review suggestions.
Observation eligibility is per-animal paid-care evidence, never a site-only guess.
"""
import json
from .reproduction import visible

SEVERITY={'routine':0,'review':1,'urgent_review':2}
RULES=(('condition_critical','physical_condition',30,False,'urgent_review'),
 ('condition_low','physical_condition',65,False,'review'),
 ('high_stress','stress',75,True,'urgent_review'),
 ('elevated_stress','stress',55,True,'review'),
 ('high_predator_pressure','predator_pressure',20,True,'urgent_review'),
 ('high_competition','competition_pressure',20,True,'review'),
 ('high_territory_stress','territory_stress',25,True,'review'),
 ('low_nutrition','nutrition',40,False,'review'))

def assess(animal):
    s=animal['state']
    found=[]
    for name,field,threshold,above,level in RULES:
        value=s.get(field)
        if type(value) is int and ((value>=threshold) if above else (value<threshold)):
            found.append((name,level))
    if s.get('health')=='critical':
        found.append(('health_record_critical','urgent_review'))
    elif s.get('health')=='needs_care':
        found.append(('health_record_needs_care','review'))
    level=max((v for _,v in found),default='routine',key=lambda x:SEVERITY[x])
    names=[x for x,_ in found]
    suggested=[]
    if any(x in names for x in ('condition_critical','condition_low',
                                'health_record_critical','health_record_needs_care')):
        suggested.append('request_veterinary_review')
    if any(x in names for x in ('high_stress','elevated_stress',
                 'high_predator_pressure','high_competition','high_territory_stress')):
        suggested.append('review_housing_and_social_conditions')
    if 'low_nutrition' in names:
        suggested.append('review_feeding_records')
    return {'attention':level,'flags':names,'suggested_reviews':suggested,
            'clinical_diagnosis':False,'action_executed':False}

def _has_table(m):
    return m.conn.execute("""SELECT 1 FROM sqlite_master WHERE type='table'
                AND name='dinosaur_observations'""").fetchone() is not None

def daily_observations(m,day):
    """Run after ecosystem and discovery, in current daily transaction."""
    row=m.conn.execute("""SELECT payload_json FROM events WHERE world_id=? AND
       game_date=? AND event_type='animal_care_daily' ORDER BY id DESC LIMIT 1""",
       (m.world_id,day)).fetchone()
    if not row:
        return {'recorded':0}
    care=json.loads(row['payload_json'])
    assignments={r['dinosaur_id']:r['person_id'] for r in care.get('animals',[])
                 if r.get('person_id') and r.get('dinosaur_id')}
    if not assignments:
        return {'recorded':0}
    _,es=m.snapshot()
    entries=[]
    for aid,pid in sorted(assignments.items()):
        animal=es.get(aid)
        person=es.get(pid,{})
        ps=person.get('state',{})
        if (not animal or animal['entity_type']!='dinosaur'
            or not visible(animal) or animal['state'].get('alive') is not True
            or person.get('entity_type')!='person' or ps.get('alive') is not True
            or ps.get('employment')!='active' or ps.get('organization_id')!='ingen'):
            continue
        if not _has_table(m):
            m.conn.execute("""CREATE TABLE dinosaur_observations(
              world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
              game_date TEXT NOT NULL,dinosaur_id TEXT NOT NULL,
              person_id TEXT NOT NULL,details_json TEXT NOT NULL,
              PRIMARY KEY(world_id,game_date,dinosaur_id))""")
        details=assess(animal)
        cur=m.conn.execute("INSERT OR IGNORE INTO dinosaur_observations VALUES(?,?,?,?,?)",
            (m.world_id,day,aid,pid,json.dumps(details,ensure_ascii=False,sort_keys=True)))
        if cur.rowcount:
            entries.append({'dinosaur_id':aid,'person_id':pid,**details})
    if entries:
        m.event(day,'dinosaur_staff_observations',{'observations':entries,
          'clinical_diagnosis':False,'automatic_actions':False,'api_calls':0})
    return {'recorded':len(entries)}

def report(g,site_id=None):
    if site_id is not None and site_id not in ('nublar','sorna'):
        raise ValueError('島はnublarまたはsornaを指定')
    day=g.context()['date']
    _,es=g.m.snapshot()
    result=[]
    if _has_table(g.m):
        rows=g.m.conn.execute("""SELECT * FROM dinosaur_observations
          WHERE world_id=? AND game_date<=? ORDER BY game_date DESC,dinosaur_id""",
          (g.m.world_id,day))
        for row in rows:
            a=es.get(row['dinosaur_id'],{})
            if a.get('entity_type')!='dinosaur' or not visible(a):
                continue
            if site_id is not None and a['state'].get('site_id')!=site_id:
                continue
            result.append({'date':row['game_date'],'dinosaur_id':row['dinosaur_id'],
                 'person_id':row['person_id'],**json.loads(row['details_json'])})
    latest={}
    for item in result:
        latest.setdefault(item['dinosaur_id'],item)
    return {'date':day,'site_id':site_id,'latest_observations':list(latest.values()),
            'historical_records':len(result),
            'review_count':sum(e['attention']!='routine' for e in latest.values()),
            'clinical_diagnosis':False,'actions_executed':False,
            'read_only':True,'api_calls':0}
