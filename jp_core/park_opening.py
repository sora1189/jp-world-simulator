"""B-01: executive-controlled InGen opening declaration with advisory risk checks.

A human-authorized, world-scoped *game administrative decision*, not a real
physical-safety certificate. Infrastructure/power/fence reviews are only
authoritative as recorded simulations and self-reported inspection evidence.
No customers, ticket sales, physical power validation or automatic opening.
Only the CommandGateway approval path may call authorize() / close().
"""
from .park_operations import ParkOperations, CATEGORIES
from .power_grid import PowerGrid
from .containment import Containment

SITE='nublar'
TABLE='park_opening_state'


class ParkOpening:
    def __init__(self, gateway):
        self.g=gateway
        self.m=gateway.m

    def _table_exists(self):
        return bool(self.m.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (TABLE,)).fetchone())

    def _stored(self):
        if not self._table_exists():
            return None
        row=self.m.conn.execute(
            "SELECT decision,decided_at FROM park_opening_state "
            "WHERE world_id=? AND site_id=?",
            (self.m.world_id,SITE)).fetchone()
        return dict(row) if row else None

    def review(self, site_id=SITE):
        if type(site_id) is not str or site_id!=SITE:
            raise ValueError('B-01の開園審査はヌブラル島のみ対応しています。')
        today=self.g.context()['date']
        site=ParkOperations(self.g).site(SITE)
        grid=PowerGrid(self.g).site(SITE)
        fences=Containment(self.g).site(SITE)

        # A capacity plan for one load does not make the entire island ready.
        # All active critical facilities must be represented by viable loads.
        loads={p['facility_id']:p for p in grid['loads']}
        critical={'control','access','enclosure','care','visitor'}
        required_facilities=[
            f for f in site['facilities'] if f['status']=='active'
            and f['category'] in critical
        ]
        missing_power=[
            f['entity_id'] for f in required_facilities
            if not loads.get(f['entity_id'],{}).get('planning_capacity_sufficient',False)
        ]
        open_enclosures=[e for e in fences['enclosures'] if e['facility_active']]
        failing_enclosures=[
            e['enclosure_id'] for e in open_enclosures
            if not e['planning_review_ready']
        ]
        checks=[
            {'id':'land_rights','ready':site['land_rights'] in ('owned','leased'),
             'evidence':site['land_rights']},
            {'id':'infrastructure','ready':site['infrastructure_prerequisites_met'],
             'evidence':site['missing_opening_prerequisites']},
            {'id':'power_planning','ready':bool(grid['is_plan_complete']
                and required_facilities and not missing_power),
             'evidence':{'active_facility_loads_missing_or_unusable':missing_power,
                         'plan_complete':grid['is_plan_complete']}},
            {'id':'containment_review','ready':bool(open_enclosures and not failing_enclosures),
             'evidence':{'inspection_not_ready':failing_enclosures,
                         'active_enclosure_count':len(open_enclosures),
                         'self_reported_not_verified':True}},
        ]
        missing=[item['id'] for item in checks if not item['ready']]
        record=self._stored()
        authorized=bool(record and record['decision']=='authorized')
        if authorized:
            status='authorized_with_warnings' if missing else 'authorized_planning_only'
        elif record and record['decision']=='closed':
            status='closed'
        else:
            status='preopening'
        return {
            'site_id':SITE,'date':today,'status':status,
            'authorization_recorded':authorized,
            'authorization_date':record['decided_at'] if record else None,
            'can_authorize':not authorized,
            'advisory_only':True,'override_available':bool(missing) and not authorized,
            'risk_warnings':missing,
            'can_close':authorized,
            'checks':checks,'missing_requirements':missing,
            'active_facilities_considered':[x['entity_id'] for x in required_facilities],
            'actual_electrical_safety_verified':False,
            'actual_fence_safety_verified':False,
            'self_reported_inspections':True,
            'visitor_admission_enabled':False,
            'tourism_income_enabled':False,
            'authorization_scope':'provisional_in_game_administrative_permission',
            'public_safety_certification':False,
            'action_executed':False,'read_only':True,'api_calls':0,
        }

    def _ensure_table(self):
        self.m.conn.execute("""CREATE TABLE IF NOT EXISTS park_opening_state(
            world_id TEXT NOT NULL REFERENCES worlds(world_id) ON DELETE CASCADE,
            site_id TEXT NOT NULL CHECK(site_id='nublar'),
            decision TEXT NOT NULL CHECK(decision IN ('authorized','closed')),
            decided_at TEXT NOT NULL,
            PRIMARY KEY(world_id,site_id)
        )""")

    def authorize(self):
        """Only call via CommandGateway.approve within the world transaction."""
        with self.m.transaction():
            review=self.review()
            if review['authorization_recorded']:
                raise ValueError('開園承認はすでに記録されています。')
            day=self.g.context()['date']
            self._ensure_table()
            self.m.conn.execute("""INSERT INTO park_opening_state
                (world_id,site_id,decision,decided_at) VALUES(?,?,'authorized',?)
                ON CONFLICT(world_id,site_id) DO UPDATE SET
                decision=excluded.decision, decided_at=excluded.decided_at""",
                (self.m.world_id,SITE,day))
            self.m.event(day,'park_opening_authorized',{
                'site_id':SITE,'approved_by':'player',
                'administrative_game_permission_only':True,
                'physical_safety_certified':False,
                'visitor_admission_enabled':False,
                'checks':[{'id':c['id'],'ready':c['ready']} for c in review['checks']],
                'override_used':bool(review['missing_requirements']),
                'risk_warnings':list(review['missing_requirements']),
                'api_calls':0})
            return {'status':'authorized_with_warnings' if review['missing_requirements'] else 'authorized',
                    'risk_warnings':list(review['missing_requirements']),
                    'override_used':bool(review['missing_requirements']),
                    'site_id':SITE,'date':day,
                    'physical_safety_certified':False,
                    'visitor_admission_enabled':False,'action_executed':True}

    def close(self):
        """Revoke administrative authorization even if infrastructure degraded."""
        with self.m.transaction():
            review=self.review()
            if not review['authorization_recorded']:
                raise ValueError('休園にする開園許可は記録されていません。')
            day=self.g.context()['date']
            self.m.conn.execute("""UPDATE park_opening_state SET
                decision='closed',decided_at=? WHERE world_id=? AND site_id=?""",
                (day,self.m.world_id,SITE))
            self.m.event(day,'park_opening_closed',{
                'site_id':SITE,'approved_by':'player',
                'visitor_admission_enabled':False,'api_calls':0})
            return {'status':'closed','site_id':SITE,'date':day,
                    'visitor_admission_enabled':False,'action_executed':True}
