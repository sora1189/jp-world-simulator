"""Phase 08-19: deterministic predator-prey pressure and resource competition.
Nonfatal game encounters; veterinary subsystem alone handles mortality.
Undiscovered participants are never identified in staff reports or events.
"""
from .reproduction import score, visible
from .dinosaur_behavior import _paddock, _environment, HERBIVORES, clamp

PREDATORS=frozenset(('tyrannosaurus','velociraptor','dilophosaurus','baryonyx',
    'metriacanthosaurus','proceratosaurus','herrerasaurus','segisaurus'))
LARGE_PREY=frozenset(('brachiosaurus','triceratops','stegosaurus'))
ATTACK_THRESHOLD=12
COMPETITION_THRESHOLD=20


def category(species):
    return 'predator' if species in PREDATORS else 'herbivore' if species in HERBIVORES else 'other'


def daily_ecosystem(m,day):
    _,es=m.snapshot()
    animals=sorted((e for e in es.values() if _paddock(e)),key=lambda e:e['entity_id'])
    groups={}
    for a in animals:
        key=(a['state'].get('site_id'),a['state'].get('location_id'))
        groups.setdefault(key,[]).append(a)
    events=[]
    processed=0
    for key,group in sorted(groups.items()):
        active=[a for a in group if _environment(es,a)
                and a['state'].get('ecosystem_last_day')!=day]
        if not active:
            continue
        attacked=set()
        for pred in active:
            ps=pred['state']
            if (category(pred['definition'].get('species_id'))!='predator'
                or ps.get('life_stage') not in ('subadult','adult')):
                continue
            prey=[a for a in active if a['entity_id'] not in attacked
                  and a['entity_id']!=pred['entity_id']
                  and a['definition'].get('species_id')!=pred['definition'].get('species_id')
                  and category(a['definition'].get('species_id'))=='herbivore']
            if not prey or score(day,pred['entity_id'],'predation')>=ATTACK_THRESHOLD:
                continue
            prey.sort(key=lambda a:(a['definition'].get('species_id') in LARGE_PREY,
                                  a['state'].get('physical_condition',100),a['entity_id']))
            target=prey[0]
            attacked.add(target['entity_id'])
            herd=sum(a['definition'].get('species_id')==target['definition'].get('species_id')
                     for a in active)
            injury=3 if herd>=3 else 6
            ts=target['state']
            ts['physical_condition']=clamp(ts.get('physical_condition',100)-injury)
            ts['stress']=clamp(ts.get('stress',0)+8)
            ts['predator_pressure']=clamp(ts.get('predator_pressure',0)+12)
            ps['hunting_pressure']=clamp(ps.get('hunting_pressure',0)+10)
            ps['stress']=clamp(ps.get('stress',0)+2)
            if visible(pred) and visible(target):
                events.append({'type':'predation_attempt','predator_id':pred['entity_id'],
                    'prey_id':target['entity_id'],'injury_units':injury})
        for a in active:
            s=a['state']
            same=[b for b in active if b['entity_id']!=a['entity_id']
                  and b['definition'].get('species_id')==a['definition'].get('species_id')]
            s['competition_pressure']=max(0,s.get('competition_pressure',0)-2)
            s['predator_pressure']=max(0,s.get('predator_pressure',0)-2)
            s['hunting_pressure']=max(0,s.get('hunting_pressure',0)-2)
            if same and score(day,a['entity_id'],'competition')<COMPETITION_THRESHOLD:
                pressure=min(12,len(same)*3)
                s['competition_pressure']=clamp(s['competition_pressure']+pressure)
                s['stress']=clamp(s.get('stress',0)+2)
                if visible(a):
                    events.append({'type':'competition','dinosaur_id':a['entity_id'],
                                   'pressure_units':pressure})
            s['ecosystem_last_day']=day
            m.save(a)
            processed+=1
    if events:
        m.event(day,'ecosystem_daily',{'incidents':events,'game_model':True,'api_calls':0})
    return {'processed':processed,'public_incidents':len(events)}


def report(g):
    day=g.context()['date']
    _,es=g.m.snapshot()
    animals=[]
    for e in sorted(es.values(),key=lambda x:x['entity_id']):
        if not _paddock(e) or not visible(e):
            continue
        s=e['state']
        animals.append({'dinosaur_id':e['entity_id'],
            'species_id':e['definition'].get('species_id'),
            'site_id':s.get('site_id'),'facility_id':s.get('location_id'),
            'ecosystem_last_day':s.get('ecosystem_last_day'),
            'competition_pressure':s.get('competition_pressure',0),
            'predator_pressure':s.get('predator_pressure',0),
            'hunting_pressure':s.get('hunting_pressure',0)})
    return {'date':day,'animals':animals,'game_model':True,'read_only':True,'api_calls':0}
