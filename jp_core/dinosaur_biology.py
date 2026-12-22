"""Deterministic, fictional dinosaur physiology (08-13).
All rates are game balance parameters, not paleobiological estimates.
A recorded ration counts on the following daily transition, not twice.
Clinical records remain distinct from calculated physical condition.
"""
from datetime import date, timedelta
from .reproduction import visible, public_state

# juvenile/adolescent boundary, adult boundary, adult ration units per day
PROFILES = {
    'velociraptor': (90, 730, 3),
    'tyrannosaurus': (180, 3650, 12),
    'dilophosaurus': (120, 1095, 4),
    'baryonyx': (150, 1825, 7),
    'metriacanthosaurus': (150, 1825, 7),
    'proceratosaurus': (90, 730, 3),
    'herrerasaurus': (90, 1095, 4),
    'segisaurus': (60, 365, 2),
    'brachiosaurus': (365, 5475, 20),
    'triceratops': (180, 2555, 10),
    'gallimimus': (90, 1095, 4),
    'parasaurolophus': (180, 1825, 8),
    'stegosaurus': (180, 2555, 10),
}
DEFAULT_PROFILE = (120, 1095, 4)


def initial_state(day):
    return {'hatched_date': day, 'age_days': 0, 'growth_units': 0,
            'growth_percent': 0, 'life_stage': 'hatchling',
            'hunger': 0, 'nutrition': 100, 'stress': 0,
            'physical_condition': 100, 'biology_last_day': day,
            'biology_profile': 'game_balance_v1', 'illness_load': 0,
            'zero_condition_days': 0}


def clamp(n):
    return max(0, min(100, n))


def daily_biology(management, day):
    """Called only inside the successful daily simulation transaction."""
    _, entities = management.snapshot()
    animals = [e for e in entities.values()
               if e['entity_type'] == 'dinosaur' and e['state'].get('alive') is True]
    if not animals:
        return
    previous = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    conn = management.conn
    exists = lambda name: conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
    rations = {}
    if exists('dinosaur_feed_log'):
        rations = {r['dinosaur_id']: r['units'] for r in conn.execute(
            """SELECT dinosaur_id,SUM(quantity) AS units FROM dinosaur_feed_log
               WHERE world_id=? AND game_date=? GROUP BY dinosaur_id""",
            (management.world_id, previous))}
    hatches = {}
    if exists('dinosaur_hatch_records'):
        hatches = {r['dinosaur_id']: r['hatched_date'] for r in conn.execute(
            "SELECT dinosaur_id,hatched_date FROM dinosaur_hatch_records WHERE world_id=?",
            (management.world_id,))}
    # Reuse enclosure planning diagnostics; no claim of actual physical safety.
    paddocks = {}
    if any(e['state'].get('housing') == 'paddock' for e in animals):
        from .commands import CommandGateway
        from .paddock_operations import PaddockOperations
        paddocks = {r['enclosure_id']: r for r in PaddockOperations(
            CommandGateway(management.store, management.world_id)).status()['paddocks']}
    for animal in sorted(animals, key=lambda x: x['entity_id']):
        s = animal['state']
        aid = animal['entity_id']
        if s.get('biology_last_day') == day:
            continue
        if 'biology_last_day' not in s:
            birth = hatches.get(aid, previous)
            s.update(initial_state(birth))
            # Missing historical nutrition cannot be reconstructed.
            s['biology_last_day'] = previous
        young, adult, ration = PROFILES.get(animal['definition'].get('species_id'), DEFAULT_PROFILE)
        age = max(0, (date.fromisoformat(day)-date.fromisoformat(s['hatched_date'])).days)
        growth = s['growth_units']
        required = max(1, (ration * (adult + min(adult, growth))) // (2 * adult))
        received = rations.get(aid, 0)
        shortage = max(0, required-received)
        if shortage:
            s['hunger'] = clamp(s['hunger'] + max(1, 12*shortage//required))
            s['nutrition'] = clamp(s['nutrition'] - max(1, 5*shortage//required))
        else:
            s['hunger'] = clamp(s['hunger'] - 20)
            s['nutrition'] = clamp(s['nutrition'] + 4)
        facility = entities.get(s.get('location_id'))
        environment_ok = bool(facility and facility['entity_type']=='facility'
            and facility['state'].get('status')=='active'
            and facility['definition'].get('location_id')==s.get('site_id'))
        if s.get('housing') == 'paddock':
            pen = paddocks.get(s.get('location_id'))
            environment_ok = bool(environment_ok and pen and not pen['operational_blockers']
                and s.get('enclosure_placement_authorized') is True)
        elif s.get('housing') != 'lab_quarantine':
            environment_ok = False
        s['stress'] = clamp(s['stress'] + (12 if not environment_ok else -4)
                            + (5 if s['hunger']>=70 else 0))
        damage = (4 if s['nutrition']<30 else 0) + (3 if s['stress']>=75 else 0)
        if damage:
            s['physical_condition'] = clamp(s['physical_condition']-damage)
        elif s['nutrition']>=70 and s['stress']<40 and shortage==0:
            s['physical_condition'] = clamp(s['physical_condition']+2)
        if s['nutrition']>=50 and s['physical_condition']>=40 and s['stress']<75:
            growth = min(adult, growth+1)
        previous_stage = s.get('life_stage')
        stage = ('adult' if growth>=adult else 'subadult' if growth>=young
                 else 'juvenile' if growth>=30 else 'hatchling')
        s.update(age_days=age, growth_units=growth, growth_percent=100*growth//adult,
                 life_stage=stage, biology_last_day=day,
                 daily_ration_required=required, daily_ration_received=received,
                 environment_ok=environment_ok)
        management.save(animal)
        if stage != previous_stage and visible(animal):
            management.event(day, 'dinosaur_growth_stage_changed', {
                'dinosaur_id': aid, 'from': previous_stage, 'to': stage,
                'age_days': age, 'game_balance': True})
        # Other daily subsystems handle diagnosis, mortality and reproduction.


def report(gateway):
    day = gateway.context()['date']
    _, entities = gateway.m.snapshot()
    return {'date': day, 'animals': [
        {'dinosaur_id': e['entity_id'], 'species_id': e['definition'].get('species_id'),
         'state': public_state(e['state']), 'profile': PROFILES.get(
             e['definition'].get('species_id'), DEFAULT_PROFILE)}
        for e in sorted(entities.values(), key=lambda x:x['entity_id'])
        if e['entity_type']=='dinosaur' and visible(e)], 'game_balance_only': True,
        'automatic_death': True, 'read_only': True, 'api_calls': 0}
