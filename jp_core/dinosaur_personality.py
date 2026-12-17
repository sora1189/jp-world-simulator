"""08-20: fictional individual temperament and herd dominance (game balance).
Undiscovered dinosaurs remain private even when influencing real hierarchy.
"""
from .reproduction import score,visible
from .dinosaur_behavior import _paddock,_environment,SOCIAL_SPECIES,clamp
TRAITS=('boldness','sociability','territoriality','curiosity')

def traits_for(animal):
    s=animal['state']
    aid=animal['entity_id']
    resilience=s.get('resilience',50)
    return {'boldness':clamp((score(aid,'boldness')+resilience)//2),
            'sociability':score(aid,'sociability'),
            'territoriality':score(aid,'territoriality'),
            'curiosity':score(aid,'curiosity')}

def dominance(animal):
    s=animal['state']
    t=s.get('temperament') or traits_for(animal)
    stage={'adult':30,'subadult':15,'juvenile':0,'hatchling':0}.get(s.get('life_stage'),0)
    return (stage+s.get('physical_condition',100)//4+
            t['boldness']//4+t['territoriality']//5-s.get('stress',0)//5)

def daily_personality(m,day):
    _,es=m.snapshot()
    groups={}
    for a in es.values():
        if _paddock(a):
            s=a['state']
            groups.setdefault((s.get('site_id'),s.get('location_id'),
                               a['definition'].get('species_id')),[]).append(a)
    processed=0
    public=[]
    for key,group in sorted(groups.items()):
        members=sorted(group,key=lambda a:a['entity_id'])
        active=[a for a in members if _environment(es,a)]
        candidates=[a for a in active if a['state'].get('life_stage') in ('adult','subadult')]
        ordered=sorted(candidates,key=lambda a:(-dominance(a),a['entity_id']))
        leader=ordered[0]['entity_id'] if len(ordered)>=2 else None
        for a in members:
            s=a['state']
            if s.get('personality_last_day')==day:
                continue
            if 'temperament' not in s:
                s['temperament']=traits_for(a)
            if a not in active or len(active)<2 or key[2] not in SOCIAL_SPECIES:
                rank='solitary'
                actual_leader=None
            else:
                actual_leader=leader
                if a['entity_id']==leader:
                    rank='alpha'
                elif len(ordered)>1 and a['entity_id']==ordered[1]['entity_id']:
                    rank='beta'
                else:
                    rank='subordinate'
            if rank=='subordinate':
                s['social_tension']=clamp(s.get('social_tension',0)+1)
            elif rank=='alpha':
                s['social_tension']=max(0,s.get('social_tension',0)-1)
            s.update(personality_last_day=day,herd_rank=rank,herd_leader_id=actual_leader)
            m.save(a)
            processed+=1
            if visible(a):
                public.append({'dinosaur_id':a['entity_id'],
                    'observed_rank':rank if not actual_leader or visible(es[actual_leader])
                                             else 'undetermined'})
    if public:
        m.event(day,'dinosaur_personality_daily',
                {'observations':public,'game_model':True,'api_calls':0})
    return {'processed':processed,'public_observations':len(public)}

def report(g):
    day=g.context()['date']
    _,es=g.m.snapshot()
    rows=[]
    for a in sorted(es.values(),key=lambda e:e['entity_id']):
        if not _paddock(a) or not visible(a):
            continue
        s=a['state']
        leader=s.get('herd_leader_id')
        safe=leader if leader in es and visible(es[leader]) else None
        rank=s.get('herd_rank','unobserved')
        if leader and safe is None:
            rank='undetermined'
        rows.append({'dinosaur_id':a['entity_id'],
                     'species_id':a['definition'].get('species_id'),
                     'site_id':s.get('site_id'),
                     'last_day':s.get('personality_last_day'),
                     'observed_rank':rank,'observed_leader_id':safe,
                     'temperament_known':False})
    return {'date':day,'animals':rows,'read_only':True,'game_balance_only':True,'api_calls':0}
