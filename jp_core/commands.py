"""Validate untrusted AI proposals; execute only with explicit human approval."""
import hashlib
import json
from contextlib import contextmanager
from uuid import uuid4
from .management import Management

# Temporary game-balance presets: days, daily USD cents, staff, units/day.
PROJECTS = {'research_specimen': (30, 500000, 3, 2),
            'research_ancient_dna': (90, 800000, 4, 3),
            'research_sequence': (90, 800000, 4, 3),
            'research_genome': (180, 1200000, 5, 4),
            'research_embryo': (180, 1200000, 5, 4),
            'research_hatch': (120, 1000000, 5, 3),
            'power': (90, 1000000, 4, 5)}
PRICES = {'lab_supplies': 10000, 'building_materials': 50000}
FIELDS = {'query': {'topic'}, 'advance': {'days'}, 'start': {'entity_id'},
          'buy_stock': {'resource', 'quantity'}, 'appoint': {'person_id', 'department_id'},
          'query_many': {'topics'}, 'park_open': {'site_id'},
          'park_close': {'site_id'}, 'unsupported': set()}


def validate(raw):
    if not isinstance(raw, str) or len(raw) > 4096:
        raise ValueError('Invalid command length')
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError('Duplicate JSON key')
            obj[k] = v
        return obj
    obj = json.loads(raw, object_pairs_hook=unique)
    if type(obj) is not dict or set(obj) != {'action', 'args'}:
        raise ValueError('Expected action and args only')
    action, args = obj['action'], obj['args']
    if type(action) is not str or action not in FIELDS or type(args) is not dict or set(args) != FIELDS[action]:
        raise ValueError('Unknown action or arguments')
    if action == 'query_many':
        topics = args['topics']
        if type(topics) is not list or not 2 <= len(topics) <= 6 or any(type(t) is not str or t not in ('overview','research','facility','organization','inventory','finance') for t in topics) or len(set(topics)) != len(topics):
            raise ValueError('Invalid report topics')
        return obj
    for k, v in args.items():
        if k in ('days', 'quantity'):
            limit = 365 if k == 'days' else 10000
            if type(v) is not int or not 1 <= v <= limit:
                raise ValueError('Number out of range')
        elif type(v) is not str or not v or len(v) > 80:
            raise ValueError('Invalid identifier')
    if action == 'query' and args['topic'] not in ('overview', 'research', 'facility', 'organization', 'inventory', 'finance'):
        raise ValueError('Unknown report')
    if action in ('park_open','park_close') and args['site_id']!='nublar':
        raise ValueError('開園管理はヌブラル島のみです。')
    if action == 'start' and args['entity_id'] not in PROJECTS:
        raise ValueError('Project not yet supported')
    if action == 'buy_stock' and args['resource'] not in PRICES:
        raise ValueError('Unknown resource')
    return obj


class AtomicManagement(Management):
    @contextmanager
    def transaction(self):
        if self.conn.in_transaction:
            yield
        else:
            with super().transaction():
                yield


    def after_day(self):
        # Enabled only when the activity table exists (legacy saves remain compatible).
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='activity_tasks'").fetchone():
            from .activity_queue import ActivityQueue
            ActivityQueue(CommandGateway(self.store,self.world_id)).tick()
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_activities'").fetchone():
            from .plan_activities import PlanActivities
            PlanActivities(CommandGateway(self.store,self.world_id)).tick()
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_cycles'").fetchone():
            from .goal_cycle import GoalCycle
            GoalCycle(CommandGateway(self.store,self.world_id)).tick()
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='organization_schedule'").fetchone():
            from .organization_scheduler import OrganizationScheduler
            OrganizationScheduler(CommandGateway(self.store,self.world_id)).tick()
            from .staff_operations import StaffOperations
            StaffOperations(CommandGateway(self.store,self.world_id)).tick()
        # Phase 07-12 is independent of the optional organization scheduler.
        # Enabled incidents observe the committed day's authoritative state,
        # still within this same advance transaction for atomic rollback.
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='world_incident_config'").fetchone():
            from .world_incidents import WorldIncidents
            WorldIncidents(CommandGateway(self.store,self.world_id)).tick()
        # Phase 07-13: derived causal arcs run AFTER Phase 07-12 incident
        # transitions. Disabled by default; existing saves remain unchanged.
        if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='causal_history_config'").fetchone():
            from .causal_history import CausalHistory
            CausalHistory(CommandGateway(self.store,self.world_id)).tick()


class CommandGateway:
    def __init__(self, store, world_id):
        self.m = AtomicManagement(store, world_id)
        self.pending = {}

    def context(self):
        w, es = self.m.snapshot()
        p = es.get('player', {})
        if (p.get('definition', {}).get('authority') != 'internal_highest' or
                p.get('state', {}).get('employment') != 'active' or p['state'].get('alive') is not True):
            raise ValueError('Active executive required')
        company = es['ingen']['state']
        return {'date': w['current_date'], 'cash_cents': company['cash_cents'],
                'staff_count': company['staff_count'], 'inventory': company.get('inventory', {}),
                'entities': [{'id': e['entity_id'], 'name': e['name'], 'type': e['entity_type'],
                              'status': e['state'].get('status', e['state'].get('employment')),
                              'progress': e['state'].get('progress')}
                             for e in es.values() if e['entity_type'] in ('research','facility','organization','person')]}

    def fingerprint(self):
        return hashlib.sha256(json.dumps(self.m.snapshot(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def propose(self, raw):
        cmd = validate(raw)
        action, args = cmd['action'], cmd['args']
        with self.m.transaction():
            context = self.context()
            if action == 'unsupported':
                return {'status': 'unsupported', 'message': '未対応の指示。状態変更なし。'}
            if action in ('query','query_many'):
                def report(topic):
                    if topic == 'finance':
                        return {k:context[k] for k in ('date','cash_cents')}
                    return context if topic == 'overview' else context['inventory'] if topic == 'inventory' else [e for e in context['entities'] if e['type'] == topic]
                if action == 'query_many':
                    return {'status':'report_many','result':{t:report(t) for t in args['topics']}}
                return {'status':'report','result':report(args['topic'])}
            token = uuid4().hex
            preview = dict(args)
            opening_review = None
            if action == 'start':
                days, cost, staff, units = PROJECTS[args['entity_id']]
                preview.update(days=days, daily_cost_cents=cost, project_cost_cents=days*cost,
                               staff=staff, resource_units_per_day=units, resource_units_total=days*units)
            elif action == 'buy_stock':
                preview['cost_cents'] = PRICES[args['resource']]*args['quantity']
            elif action in ('park_open','park_close'):
                from .park_opening import ParkOpening
                review=ParkOpening(self).review(args['site_id'])
                preview['opening_review']=review
                # Keep an immutable copy: callers can modify the returned preview.
                opening_review=json.dumps(review, sort_keys=True, ensure_ascii=False)
                if action=='park_open' and not review['can_authorize']:
                    return {'status':'blocked','action':action,'preview':preview,
                            'message':'この世界線では既に開園しています。'}
                if action=='park_open' and review['missing_requirements']:
                    preview['override_warning']='安全・設備の不備があります。経営者承認で強行開園できます。'
                    preview['override_required']=True
                if action=='park_close' and not review['can_close']:
                    return {'status':'blocked','action':action,'preview':preview,
                            'message':'休園対象の開園許可がありません。'}
            self.pending.clear()
            self.pending[token] = (cmd, self.fingerprint(), opening_review)
            return {'status': 'approval_required', 'token': token, 'action': action, 'preview': preview,
                    'note': '実行時に条件を再確認。時間進行の総支出は状況により変動。'}

    def approve(self, token):
        if token not in self.pending:
            raise ValueError('Unknown or used approval')
        cmd, fingerprint, opening_review = self.pending.pop(token)
        a, x = cmd['action'], cmd['args']
        with self.m.transaction():
            self.context()
            if self.fingerprint() != fingerprint:
                raise ValueError('World changed; request a new proposal')
            if opening_review is not None:
                from .park_opening import ParkOpening
                current_review = ParkOpening(self).review(x['site_id'])
                if json.dumps(current_review, sort_keys=True, ensure_ascii=False) != opening_review:
                    raise ValueError('Opening review changed; request a new proposal')
            if a == 'advance':
                result = self.m.advance(x['days'])
            elif a == 'start':
                eid = x['entity_id']
                days, cost, staff, units = PROJECTS[eid]
                if self.context()['cash_cents'] < days*cost:
                    raise ValueError('Insufficient project budget (excludes overhead)')
                result = self.m.start_project(eid, days, cost, staff, units)
            elif a == 'buy_stock':
                resource = x['resource']
                result = self.m.buy_stock(resource, x['quantity'], PRICES[resource], token)
            elif a == 'appoint':
                result = self.m.appoint(x['person_id'], x['department_id'])
            elif a == 'park_open':
                from .park_opening import ParkOpening
                result=ParkOpening(self).authorize()
            elif a == 'park_close':
                from .park_opening import ParkOpening
                result=ParkOpening(self).close()
            else:
                raise ValueError('Not executable')
            w, _ = self.m.snapshot()
            self.m.event(w['current_date'], 'command_executed', {'approval_id': token, 'command': cmd})
            return {'status': 'executed', 'action': a, 'result': result, 'date': w['current_date'], 'cash_cents': self.context()['cash_cents']}

    def reject(self, token):
        self.pending.pop(token, None)
