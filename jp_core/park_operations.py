"""Phase 08-01: evidence-based park site readiness and power coverage.

A read-only projection over 1985 scenario entities. No imaginary construction,
power production, working fences, dinosaurs, customers, costs or openings.
Where the save lacks a required entity, report the missing prerequisite rather
than constructing it or assuming it works.
"""
from collections import Counter

# Local, explicitly provisional game-design rules. Distinct from film canon.
REQUIREMENTS={
    'research':('lab',),
    'control':('control',),
    'electricity':('power',),
    'logistics':('access',),
    'containment':('enclosure',),
    'care':('care',),
    'visitor':('visitor',),
    'security':('security_staff',),
}
CATEGORIES={
    'lab_initial':'lab',
    'control_room':'control',
    'power':'power',
    'east_dock':'access',
    'helipad':'access',
    'raptor_pen':'enclosure',
    'visitor_center':'visitor',
}
# Future facilities may use a declarative definition rather than fixed IDs.
ALLOWED={'lab','control','power','access','enclosure','care','visitor'}
SITE_IDS=('nublar','sorna')


class ParkOperations:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def site(self,site_id):
        if type(site_id) is not str or site_id not in SITE_IDS:
            raise ValueError('対応するサイトは nublar または sorna です。')
        today=self.g.context()['date']   # executive permission check
        _,entities=self.m.snapshot()
        site=entities.get(site_id)
        if not site or site['entity_type']!='location':
            raise ValueError('サイトが存在しません。')
        facilities=sorted(
            (e for e in entities.values()
             if e['entity_type']=='facility'
             and e['definition'].get('location_id')==site_id),
            key=lambda e:e['entity_id'])
        seen={cat:[] for cat in ALLOWED}
        for f in facilities:
            cat=CATEGORIES.get(f['entity_id'],f['definition'].get('park_role'))
            if cat in ALLOWED and f['state'].get('status')=='active':
                seen[cat].append(f['entity_id'])
        security=entities.get('dept_security')
        head=(entities.get(security['state'].get('head_id'))
              if security else None)
        security_ok=bool(security and security['state'].get('status')=='active'
                         and head and head['entity_type']=='person'
                         and head['state'].get('employment')=='active'
                         and head['state'].get('alive') is True
                         and head['state'].get('organization_id')=='ingen')
        checks=[]
        for role in ('research','control','electricity','logistics',
                     'containment','care','visitor','security'):
            required=REQUIREMENTS[role]
            if role=='security':
                satisfied=security_ok
                evidence=[head['entity_id']] if satisfied else []
            else:
                evidence=sorted({eid for cat in required for eid in seen[cat]})
                satisfied=bool(evidence)
            checks.append({'area':role,'ready':satisfied,
                           'evidence_entities':evidence,
                           'reason':('actual_active_state' if satisfied
                                     else 'no_authoritative_active_evidence')})
        active=[{'entity_id':f['entity_id'],
                 'name':f['name'],'status':f['state'].get('status','unknown'),
                 'category':CATEGORIES.get(f['entity_id'],
                             f['definition'].get('park_role','unclassified'))}
                for f in facilities]
        required_open=('control','electricity','logistics','containment',
                       'care','visitor','security')
        ready={x['area'] for x in checks if x['ready']}
        missing=[a for a in required_open if a not in ready]
        # B-01 stores only a human game-administrative decision.
        # It is not a physical safety certificate or visitor admission.
        recorded=self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='park_opening_state'"
        ).fetchone()
        authorization=False
        if recorded and site_id=='nublar':
            authorization=bool(self.m.conn.execute(
                "SELECT 1 FROM park_opening_state WHERE world_id=? AND site_id=? AND decision='authorized'",
                (self.m.world_id,site_id)).fetchone())
        # Fully populated facilities are necessary, not sufficient, for opening.
        # No assumption that fences work, dinosaurs are safe, or visitors arrive.
        return {'date':today,'site_id':site_id,'site_name':site['name'],
                'land_rights':site['state'].get('land_rights','unconfirmed'),
                'facilities':active,'checks':checks,
                'infrastructure_prerequisites_met':not missing,
                'missing_opening_prerequisites':missing,
                'opening_authorized':authorization,
                'visitor_admission_enabled':False,
                'opening_scope':'provisional_in_game_administrative_permission',
                'power_supply_present':bool(seen['power']),
                'power_capacity_verified':False,
                'power_load_verified':False,
                'animal_welfare_verified':False,
                'visitor_safety_verified':False,
                'status':('administratively_authorized' if authorization
                          else 'infrastructure_candidate' if not missing
                          else 'infrastructure_incomplete'),
                'rule_basis':'provisional_park_design_not_film_canon',
                'action_executed':False,'api_calls':0,'read_only':True}

    def overview(self):
        return {'date':self.g.context()['date'],
                'sites':[self.site(site_id) for site_id in SITE_IDS],
                'action_executed':False,'api_calls':0,'read_only':True}
