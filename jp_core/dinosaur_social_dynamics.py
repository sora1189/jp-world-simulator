"""08-21: small, deterministic temperament-driven welfare effects.

Runs after 08-20 ranking. Acts on actual animals, but events and reports
include known individuals only. The existing veterinary system owns deaths,
and no unapproved purchases, transfers or feeding occur here.
"""
from .dinosaur_behavior import _paddock,_environment,clamp
from .dinosaur_personality import traits_for
from .reproduction import visible


def daily_social_dynamics(m,day):
    _,es=m.snapshot()
    animals=sorted((e for e in es.values() if _paddock(e)),
                   key=lambda e:e['entity_id'])
    changes=[]
    processed=0
    for a in animals:
        s=a['state']
        if s.get('social_dynamics_last_day')==day:
            continue
        if not _environment(es,a):
            continue
        traits=s.get('temperament') or traits_for(a)
        rank=s.get('herd_rank','solitary')
        mode=s.get('behavior_mode','resting')
        condition=s.get('physical_condition',100)
        # Temperament modifies response to the actual same-day experience.
        stress_delta=0
        if mode=='socializing':
            stress_delta=-3 if traits['sociability']>=60 else 2 if traits['sociability']<30 else -1
        elif mode=='agitated':
            stress_delta=4 if traits['territoriality']>=70 else 1
        elif mode=='exploring':
            stress_delta=-2 if traits['curiosity']>=60 else 1
        elif mode=='searching_for_food':
            stress_delta=3 if traits['boldness']<30 else 1
        if rank=='subordinate':
            stress_delta+=2
        elif rank=='alpha':
            stress_delta-=1
        # High competition is harder on shy, low-boldness animals.
        if s.get('competition_pressure',0)>=8 and traits['boldness']<30:
            stress_delta+=2
        before=s.get('stress',0)
        s['stress']=clamp(before+stress_delta)
        s['social_dynamics_last_day']=day
        s['social_stress_delta']=s['stress']-before
        # No extra injuries or direct deaths.
        if s.get('physical_condition',100)!=condition:
            raise ValueError('Social dynamics cannot directly alter physical health')
        m.save(a)
        processed+=1
        if visible(a):
            changes.append({'dinosaur_id':a['entity_id'],
                            'observed_behavior':mode,'stress_delta':s['social_stress_delta']})
    if changes:
        m.event(day,'dinosaur_social_dynamics_daily',
                {'animals':changes,'game_model':True,'api_calls':0})
    return {'processed':processed,'public_count':len(changes)}


def report(g):
    day=g.context()['date']
    _,es=g.m.snapshot()
    animals=[]
    for e in sorted(es.values(),key=lambda x:x['entity_id']):
        if not _paddock(e) or not visible(e):
            continue
        s=e['state']
        animals.append({'dinosaur_id':e['entity_id'],
                        'last_day':s.get('social_dynamics_last_day'),
                        'observed_behavior':s.get('behavior_mode','unobserved'),
                        'stress':s.get('stress',0),
                        'social_stress_delta':s.get('social_stress_delta',0)})
    return {'date':day,'animals':animals,'read_only':True,
            'game_balance_only':True,'api_calls':0}
