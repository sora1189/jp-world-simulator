"""Phase 08-18: deterministic animal behavior within an existing enclosure.

One daily transition per living paddock animal. This is fictional gameplay,
not actual paleontology or a physical predator/containment simulation.
Hidden natural offspring can forage but cannot create staff reports or feed
ledger entries; captive feeding still uses paid stocks.
"""
from .reproduction import score, visible, public_state

SOCIAL_SPECIES=frozenset(('velociraptor','gallimimus','parasaurolophus',
                         'triceratops','brachiosaurus'))
TERRITORIAL_SPECIES=frozenset(('tyrannosaurus','velociraptor','dilophosaurus',
                              'baryonyx','metriacanthosaurus','herrerasaurus'))
HERBIVORES=frozenset(('brachiosaurus','triceratops','gallimimus',
                      'parasaurolophus','stegosaurus'))
HIDDEN_FORAGE_HERBIVORE=80
HIDDEN_FORAGE_OTHER=65


def clamp(n):
    return max(0,min(100,n))


def _paddock(e):
    return (e['entity_type']=='dinosaur' and e['state'].get('alive') is True
            and e['state'].get('housing')=='paddock')


def _environment(es,animal):
    s=animal['state']
    facility=es.get(s.get('location_id'),{})
    site=es.get(s.get('site_id'),{})
    return (facility.get('entity_type')=='facility'
            and facility.get('state',{}).get('status')=='active'
            and facility.get('definition',{}).get('location_id')==s.get('site_id')
            and site.get('state',{}).get('land_rights') in ('owned','leased'))


def daily_behavior(m,day):
    """After clinical care, before reproduction, inside day's transaction.

    Only state changes describe undiscovered animals; no events disclose them.
    Idempotence is per entity and day, even after a restart.
    """
    _,es=m.snapshot()
    animals=sorted((e for e in es.values() if _paddock(e)),
                   key=lambda e:e['entity_id'])
    if not animals:
        return {'day':day,'processed':0}
    groups={}
    for animal in animals:
        s=animal['state']
        key=(s.get('site_id'),s.get('location_id'))
        groups.setdefault(key,[]).append(animal)
    processed=0
    public_changes=[]
    for animal in animals:
        s=animal['state']
        if s.get('behavior_last_day')==day:
            continue
        aid=animal['entity_id']
        species=animal['definition'].get('species_id')
        key=(s.get('site_id'),s.get('location_id'))
        group=groups[key]
        environment=_environment(es,animal)
        # Other individuals, including unknown offspring, affect real ecology
        # but their identity and their number are not exposed to staff.
        same_species=[e for e in group if e['definition'].get('species_id')==species
                      and e['entity_id']!=aid]
        rivals=[e for e in same_species if e['state'].get('life_stage')=='adult']
        mode='resting'
        tension=max(0,int(s.get('social_tension',0))-3)
        territorial=max(0,int(s.get('territory_stress',0))-3)
        forage=False
        if not environment:
            mode='sheltering'
            s['stress']=clamp(s.get('stress',0)+3)
        elif (not visible(animal) and s.get('origin')=='natural'
              and score(day,aid,'wild_forage')<
              (HIDDEN_FORAGE_HERBIVORE if species in HERBIVORES else HIDDEN_FORAGE_OTHER)):
            mode='foraging'
            forage=True
            s['nutrition']=clamp(s.get('nutrition',100)+8)
            s['hunger']=clamp(s.get('hunger',0)-18)
        elif same_species and species in SOCIAL_SPECIES:
            mode='socializing'
            s['stress']=clamp(s.get('stress',0)-2)
            tension=max(0,tension-2)
        elif s.get('hunger',0)>=60:
            mode='searching_for_food'
        elif score(day,aid,'activity')<40:
            mode='exploring'
        # A successful forage is this day's primary activity: a second
        # territory roll must not replace the forage outcome or add injuries.
        if (environment and not forage and species in TERRITORIAL_SPECIES
            and s.get('life_stage')=='adult' and rivals):
            # Approx. 8% / game-day chance per animal, deterministic.
            if score(day,aid,'territory')<8:
                territorial=clamp(territorial+12)
                tension=clamp(tension+8)
                s['stress']=clamp(s.get('stress',0)+7)
                s['physical_condition']=clamp(s.get('physical_condition',100)-3)
                # Do not identify any rival in public state or events.
                mode='agitated'
        s.update(behavior_last_day=day,behavior_mode=mode,
                 social_tension=tension,territory_stress=territorial,
                 foraging_success=forage)
        m.save(animal)
        processed+=1
        if visible(animal):
            public_changes.append({'dinosaur_id':aid,'mode':mode})
    if public_changes:
        m.event(day,'animal_behavior_daily',{'observed_animals':public_changes,
            'reported_only_known_animals':True,'api_calls':0})
    return {'day':day,'processed':processed,'observed_count':len(public_changes)}


def report(g):
    day=g.context()['date']
    _,es=g.m.snapshot()
    animals=[]
    for e in sorted(es.values(),key=lambda x:x['entity_id']):
        if not _paddock(e) or not visible(e):
            continue
        state=public_state(e['state'])
        animals.append({'dinosaur_id':e['entity_id'],
            'species_id':e['definition'].get('species_id'),
            'site_id':state.get('site_id'),
            'facility_id':state.get('location_id'),
            'last_day':state.get('behavior_last_day'),
            'mode':state.get('behavior_mode','unobserved'),
            'social_tension':state.get('social_tension',0),
            'territory_stress':state.get('territory_stress',0)})
    return {'date':day,'animals':animals,
            'game_balance_only':True,'read_only':True,'api_calls':0}
