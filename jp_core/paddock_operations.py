"""08-12: explicit in-game paddock configuration, placement and return.
Planning checks plus executive attestation gate game-state movement only.
No physical safety certification, autonomous transfer or visitor admission.
"""
import json
from .reproduction import visible
from .containment import Containment
from .dinosaur_care import DinosaurCare, DIETS
from .dinosaur_lifecycle import DinosaurLifecycle
from .dino_research import DinoResearch
from .park_operations import SITE_IDS, CATEGORIES


class PaddockOperations:
    def __init__(self, gateway):
        self.g = gateway
        self.m = gateway.m

    def _configs(self):
        exists = self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='paddock_config'"
        ).fetchone()
        if not exists:
            return {}
        return {r['enclosure_id']: dict(r) for r in self.m.conn.execute(
            "SELECT * FROM paddock_config WHERE world_id=?", (self.m.world_id,))}

    @staticmethod
    def _occupants(entities, enclosure_id):
        return sorted((e for e in entities.values()
                       if e['entity_type'] == 'dinosaur'
                       and e['state'].get('alive') is True and visible(e)
                       and e['state'].get('location_id') == enclosure_id),
                      key=lambda e: e['entity_id'])

    def configure(self, enclosure_id, species_id, capacity, caretaker_id, evidence):
        if type(capacity) is not int or not 1 <= capacity <= 10000:
            raise ValueError('定員は1～10000の整数です。')
        evidence = DinosaurLifecycle._evidence(evidence)
        with self.m.transaction():
            day = self.g.context()['date']
            _, es = self.m.snapshot()
            enclosure = Containment(self.g)._enclosure(es, enclosure_id)
            DinoResearch._species(es, species_id)
            DinoResearch._scientist(es, caretaker_id)
            if enclosure_id == 'raptor_pen' and species_id != 'velociraptor':
                raise ValueError('ラプトル隔離檻はヴェロキラプトル専用です。')
            occupants = self._occupants(es, enclosure_id)
            if len(occupants) > capacity or any(
                    e['definition'].get('species_id') != species_id for e in occupants):
                raise ValueError('現在の収容個体に反する設定です。')
            old = self._configs().get(enclosure_id)
            if old and (old['species_id'], old['capacity'], old['caretaker_id'],
                        old['evidence']) == (species_id, capacity, caretaker_id, evidence):
                return {'status': 'unchanged', 'action_executed': False}
            self.m.conn.execute("""CREATE TABLE IF NOT EXISTS paddock_config(
                world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
                enclosure_id TEXT NOT NULL, species_id TEXT NOT NULL,
                capacity INTEGER NOT NULL CHECK(capacity>0),
                caretaker_id TEXT NOT NULL, evidence TEXT NOT NULL,
                updated_date TEXT NOT NULL, PRIMARY KEY(world_id,enclosure_id))""")
            self.m.conn.execute("""INSERT INTO paddock_config VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(world_id,enclosure_id) DO UPDATE SET
                species_id=excluded.species_id, capacity=excluded.capacity,
                caretaker_id=excluded.caretaker_id, evidence=excluded.evidence,
                updated_date=excluded.updated_date""",
                (self.m.world_id, enclosure_id, species_id, capacity,
                 caretaker_id, evidence, day))
            self.m.event(day, 'paddock_configured', {
                'enclosure_id': enclosure_id, 'species_id': species_id,
                'capacity': capacity, 'caretaker_id': caretaker_id,
                'evidence': evidence, 'previous': old,
                'provisional_game_rule': True, 'api_calls': 0})
            return {'status': 'configured', 'action_executed': True}

    def status(self, site_id=None):
        if site_id is not None and (type(site_id) is not str or site_id not in SITE_IDS):
            raise ValueError('島はnublarまたはsornaです。')
        day = self.g.context()['date']
        _, es = self.m.snapshot()
        configs = self._configs()
        rows = []
        for site in (SITE_IDS if site_id is None else (site_id,)):
            rights = es[site]['state'].get('land_rights') in ('owned', 'leased')
            for enclosure in Containment(self.g).site(site)['enclosures']:
                eid = enclosure['enclosure_id']
                config = configs.get(eid)
                occupants = self._occupants(es, eid)
                blockers = []
                if not rights:
                    blockers.append('land_rights_missing')
                if not enclosure['planning_review_ready']:
                    blockers.append('containment_planning_not_ready')
                if not config:
                    blockers.append('configuration_missing')
                else:
                    try:
                        DinoResearch._scientist(es, config['caretaker_id'])
                        DinoResearch._species(es, config['species_id'])
                    except ValueError:
                        blockers.append('configuration_invalid')
                    if any(e['definition'].get('species_id') != config['species_id']
                           or e['state'].get('site_id') != site
                           or e['state'].get('housing') != 'paddock'
                           for e in occupants):
                        blockers.append('occupant_mismatch')
                    if len(occupants) > config['capacity']:
                        blockers.append('over_capacity')
                free = max(0, config['capacity'] - len(occupants)) if config else 0
                rows.append({'enclosure_id': eid, 'site_id': site,
                             'configuration': config, 'occupant_ids': [e['entity_id'] for e in occupants],
                             'occupancy': len(occupants), 'free_slots': free,
                             'operational_blockers': blockers,
                             'game_placement_ready': not blockers and free > 0,
                             'actual_physical_safety_verified': False})
        return {'date': day, 'paddocks': rows, 'read_only': True,
                'automatic_transfer': False, 'opening_authorized': False, 'api_calls': 0}

    def transfer(self, dinosaur_id, enclosure_id, caretaker_id, evidence):
        evidence = DinosaurLifecycle._evidence(evidence)
        with self.m.transaction():
            day = self.g.context()['date']
            _, es = self.m.snapshot()
            animal = DinosaurCare._animal(es, dinosaur_id)
            DinoResearch._scientist(es, caretaker_id)
            target = Containment(self.g)._enclosure(es, enclosure_id)
            state = animal['state']
            site = state.get('site_id')
            if target['definition']['location_id'] != site:
                raise ValueError('島をまたぐ移送は未実装です。')
            if state.get('housing') == 'paddock' and state.get('location_id') == enclosure_id:
                return {'status': 'unchanged', 'action_executed': False}
            if state.get('housing') not in ('lab_quarantine', 'paddock'):
                raise ValueError('現在の収容状態が不明です。')
            if (state.get('health') != 'stable' or state.get('physical_condition',100)<65
                or state.get('nutrition',100)<50 or state.get('stress',0)>=75):
                raise ValueError('安定した健康記録が必要です。')
            source = es.get(state.get('location_id'))
            expected_role = 'lab' if state['housing'] == 'lab_quarantine' else 'enclosure'
            if (not source or source['entity_type'] != 'facility'
                or CATEGORIES.get(source['entity_id'], source['definition'].get('park_role')) != expected_role
                or source['definition'].get('location_id') != site
                or source['state'].get('status') != 'active'):
                raise ValueError('移送元の収容施設が利用できません。')
            row = next(x for x in self.status(site)['paddocks'] if x['enclosure_id'] == enclosure_id)
            if not row['game_placement_ready']:
                raise ValueError('区画の準備条件または空き定員を満たしていません。')
            config = row['configuration']
            if animal['definition'].get('species_id') != config['species_id']:
                raise ValueError('区画の指定種と一致しません。')
            care = DinosaurCare(self.g).status(site)
            feeding = next(x for x in care['animals'] if x['dinosaur_id'] == dinosaur_id)
            if (feeding['days_since_feed'] is None or not 0 <= feeding['days_since_feed'] <= 7
                or not any(s['feed_type'] == DIETS.get(config['species_id']) and s['quantity'] > 0
                           for s in care['stock'])):
                raise ValueError('有効な給餌記録と島の餌在庫が必要です。')
            return self._move(animal, enclosure_id, 'paddock', caretaker_id, evidence, day)

    def force_release(self, dinosaur_id, enclosure_id, evidence):
        """Executive override: move a real living dinosaur despite *planning* warnings.

        Records the placement as high risk; never fabricates enclosure safety,
        funds, staff, transport equipment, injury or an escape event.
        """
        evidence = DinosaurLifecycle._evidence(evidence)
        with self.m.transaction():
            day = self.g.context()['date']
            _, es = self.m.snapshot()
            animal = DinosaurCare._animal(es, dinosaur_id)
            target = Containment(self.g)._enclosure(es, enclosure_id)
            state = animal['state']
            site = state.get('site_id')
            if target['definition'].get('location_id') != site:
                raise ValueError('別の島への輸送はこの命令ではできません。')
            if state.get('housing') not in ('lab_quarantine', 'paddock'):
                raise ValueError('個体の現在の収容状態が不明です。')
            if state.get('housing') == 'paddock' and state.get('location_id') == enclosure_id:
                return {'status': 'unchanged', 'action_executed': False}
            previous = es.get(state.get('location_id'))
            if not previous or previous['entity_type'] != 'facility':
                raise ValueError('移送元が存在しません。')
            row = next(x for x in self.status(site)['paddocks']
                       if x['enclosure_id'] == enclosure_id)
            warnings = list(row['operational_blockers'])
            if target['state'].get('status') != 'active':
                warnings.append('enclosure_unfinished_or_inactive')
            if state.get('health') != 'stable':
                warnings.append('dinosaur_health_not_stable')
            if not row['configuration']:
                warnings.append('species_capacity_and_caretaker_unconfigured')
            else:
                if animal['definition'].get('species_id') != row['configuration']['species_id']:
                    warnings.append('species_mismatch')
                if row['free_slots'] <= 0:
                    warnings.append('capacity_exceeded')
            care = DinosaurCare(self.g).status(site)
            feeding = next((x for x in care['animals'] if x['dinosaur_id'] == dinosaur_id),None)
            if not feeding or feeding['days_since_feed'] is None or feeding['days_since_feed'] > 7:
                warnings.append('feeding_record_missing_or_stale')
            warnings = sorted(set(warnings))
            previous_location = state.get('location_id')
            state.update(location_id=enclosure_id, housing='paddock',
                         enclosure_placement_authorized=True,
                         welfare_verified=False,
                         executive_override=True,
                         containment_risk_warnings=warnings)
            self.m.save(animal)
            self.m.event(day, 'dinosaur_force_released', {
                'dinosaur_id': dinosaur_id, 'previous_facility_id': previous_location,
                'enclosure_id': enclosure_id, 'warnings': warnings,
                'executive_override': True, 'approved_by': 'player',
                'evidence': evidence, 'actual_physical_safety_verified': False,
                'escape_simulated': False, 'api_calls': 0})
            return {'status':'released_at_risk', 'dinosaur_id':dinosaur_id,
                    'enclosure_id':enclosure_id,'warnings':warnings,
                    'executive_override':True,'action_executed':True,
                    'escape_simulated':False}

    def return_to_lab(self, dinosaur_id, facility_id, caretaker_id, evidence):
        evidence = DinosaurLifecycle._evidence(evidence)
        DinosaurLifecycle._id(facility_id, '研究室ID')
        with self.m.transaction():
            day = self.g.context()['date']
            _, es = self.m.snapshot()
            animal = DinosaurCare._animal(es, dinosaur_id)
            DinoResearch._scientist(es, caretaker_id)
            state = animal['state']
            target = es.get(facility_id)
            if (not target or target['entity_type'] != 'facility'
                or CATEGORIES.get(facility_id, target['definition'].get('park_role')) != 'lab'
                or target['definition'].get('location_id') != state.get('site_id')
                or target['state'].get('status') != 'active'):
                raise ValueError('同じ島の稼働中研究室が必要です。')
            if state.get('housing') == 'lab_quarantine' and state.get('location_id') == facility_id:
                return {'status': 'unchanged', 'action_executed': False}
            if state.get('housing') != 'paddock':
                raise ValueError('パドック収容個体のみ対象です。')
            return self._move(animal, facility_id, 'lab_quarantine', caretaker_id, evidence, day)

    def _move(self, animal, facility_id, housing, caretaker_id, evidence, day):
        state = animal['state']
        previous = state.get('location_id')
        state.update(location_id=facility_id, housing=housing,
                     enclosure_placement_authorized=(housing == 'paddock'),
                     welfare_verified=False)
        self.m.save(animal)
        self.m.event(day, 'dinosaur_housing_transferred', {
            'dinosaur_id': animal['entity_id'], 'previous_facility_id': previous,
            'facility_id': facility_id, 'housing': housing,
            'caretaker_id': caretaker_id, 'evidence': evidence,
            'human_attested': True, 'actual_physical_safety_verified': False,
            'api_calls': 0})
        return {'status': 'transferred', 'dinosaur_id': animal['entity_id'],
                'facility_id': facility_id, 'housing': housing, 'action_executed': True,
                'actual_physical_safety_verified': False}
