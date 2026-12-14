"""Phase 07-04: opt-in, deterministic game-date organizational scheduler.

The scheduler maintains *review reminders* and an executive inbox. It does not
call AI, assign staff, spend or reserve money, send cross-department requests,
or make approval decisions. Default OFF on existing worlds.
"""
import json
from datetime import date, timedelta
from .organization_goals import CATALOG, OrganizationGoals
from .department_plans import DepartmentPlans
from .department_requests import DepartmentRequests
from .budget_requests import BudgetRequests
from .department_desk_work import DepartmentDeskWork
from .staff_operations import StaffOperations

INTERVAL_DAYS = 7
MAX_INBOX = 100


class OrganizationScheduler:
    def __init__(self, gateway):
        self.g = gateway

    def _table(self):
        self.g.m.conn.execute("""CREATE TABLE IF NOT EXISTS organization_schedule (
            world_id TEXT PRIMARY KEY REFERENCES worlds(world_id) ON DELETE CASCADE,
            enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
            last_review_date TEXT,
            next_review_date TEXT NOT NULL,
            last_signature TEXT NOT NULL DEFAULT ''
        )""")

    def _state(self):
        row = self.g.m.conn.execute("""SELECT enabled,last_review_date,
                next_review_date,last_signature FROM organization_schedule WHERE world_id=?""",
                (self.g.m.world_id,)).fetchone() if self.g.m.conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='organization_schedule'"
                ).fetchone() else None
        return dict(row) if row else None

    def status(self):
        now = self.g.context()['date']
        state = self._state()
        return {'enabled': bool(state and state['enabled']),
                'game_date': now,
                'interval_days': INTERVAL_DAYS,
                'last_review_date': state['last_review_date'] if state else None,
                'next_review_date': state['next_review_date'] if state and state['enabled'] else None,
                'api_calls': 0, 'action_executed': False}

    def set_enabled(self, enabled):
        if type(enabled) is not bool:
            raise ValueError('enabled must be boolean')
        with self.g.m.transaction():
            now = self.g.context()['date']
            self._table()
            old = self._state()
            if old and bool(old['enabled']) == enabled:
                return self.status()
            next_date = (date.fromisoformat(now)+timedelta(days=INTERVAL_DAYS)).isoformat()
            self.g.m.conn.execute("""INSERT INTO organization_schedule
                (world_id,enabled,last_review_date,next_review_date,last_signature)
                VALUES(?,?,?,?,?) ON CONFLICT(world_id) DO UPDATE SET
                enabled=excluded.enabled,
                next_review_date=excluded.next_review_date,
                last_signature=excluded.last_signature""",
                (self.g.m.world_id, int(enabled), None, next_date, ''))
            self.g.m.event(now, 'organization_schedule_setting',
                           {'enabled': enabled, 'next_review_date': next_date if enabled else None})
            return self.status()

    def inbox(self, limit=30):
        self.g.context()
        if type(limit) is not int or not 1 <= limit <= MAX_INBOX:
            raise ValueError('Inbox limit must be 1-100')
        goals = OrganizationGoals(self.g)
        plans = DepartmentPlans(self.g)
        items = []
        for scope in CATALOG:
            if scope == 'ingen':
                continue
            view = goals.view(scope)
            if view['organization_status'] != 'active':
                continue
            if not view['responsible_person_id']:
                items.append({'category':'department_head_required',
                              'scope':scope, 'priority':90, 'reference':scope,
                              'review_only':True})
                continue
            current = plans.current(scope)
            if not current or current['stale']:
                items.append({'category':'department_plan_review',
                              'scope':scope, 'priority':65 if not current else 85,
                              'reference':scope, 'review_only':True})

        requests = DepartmentRequests(self.g)
        for item in requests.list(limit=100):
            if item['status'] != 'pending':
                continue
            data = item['request']
            target = goals.view(data['target'])
            try:
                latest = requests.preview(data['source'], data['target'], data['task_id'])
                fresh = all(latest[k] == data[k] for k in (
                    'source','target','source_head_id','source_plan_id',
                    'source_goal_id','task_id','task_title','request_kind'))
            except ValueError:
                fresh = False
            if not fresh:
                category, priority = 'coordination_recheck', 85
            elif not target['responsible_person_id']:
                category, priority = 'coordination_waiting_for_head', 75
            else:
                category, priority = 'coordination_response_required', 70
            items.append({'category':category, 'scope':data['target'],
                          'priority':priority, 'reference':item['request_id'],
                          'review_only':True})

        budgets = BudgetRequests(self.g)
        cash = self.g.context()['cash_cents']
        for item in budgets.list(limit=100):
            if item['status'] != 'pending':
                continue
            data = item['request']
            try:
                current = budgets.preview(data['scope'])
                fresh = all(current[k] == data[k] for k in (
                    'scope','head_id','source_plan_id','option_id','goal_id',
                    'title','estimated_cost_cents','pricing_basis'))
            except ValueError:
                fresh = False
            if not fresh:
                category, priority = 'budget_recheck', 95
            elif data['estimated_cost_cents'] > cash:
                category, priority = 'budget_insufficient_funds', 95
            else:
                category, priority = 'budget_decision_required', 80
            items.append({'category':category, 'scope':data['scope'],
                          'priority':priority, 'reference':item['request_id'],
                          'review_only':True})

        # Only active, unreviewed draft outlines belong in the executive inbox.
        for row in DepartmentDeskWork(self.g).list(limit=100):
            if row['state'] != 'draft_prepared':
                continue
            current = plans.current(row['scope'])
            if not current or current['stale'] or current['plan_id'] != row['plan_id']:
                continue
            items.append({'category':'department_draft_review','scope':row['scope'],
                          'priority':55,'reference':row['plan_id']+':'+row['step_id'],
                          'review_only':True})

        for item in StaffOperations(self.g).completed_reports(limit=100):
            items.append({'category':'internal_staff_work_report',
                          'scope':item['scope'], 'priority':60,
                          'reference':item['plan_id']+':'+item['step_id'],
                          'person_id':item['person_id'],
                          'review_only':True})

        items.sort(key=lambda x: (-x['priority'],x['scope'],x['category'],x['reference']))
        return {'game_date':self.g.context()['date'], 'total':len(items),
                'items':items[:limit], 'truncated':len(items)>limit,
                'api_calls':0,'action_executed':False}

    def tick(self):
        """Review only on or after the scheduled game day; idempotent."""
        with self.g.m.transaction():
            now = self.g.context()['date']
            row = self._state()
            if not row or not row['enabled']:
                return {'status':'disabled',**self.status()}
            if now < row['next_review_date']:
                return {'status':'not_due',**self.status()}
            # Draft internal work is part of the same weekly cycle.
            desk = DepartmentDeskWork(self.g).tick()
            inbox = self.inbox(MAX_INBOX)
            # Date-based interval; coalesce missed cycles into a single review.
            next_due = (date.fromisoformat(now)+timedelta(days=INTERVAL_DAYS)).isoformat()
            self.g.m.conn.execute("""UPDATE organization_schedule
                SET last_review_date=?,next_review_date=? WHERE world_id=?""",
                (now,next_due,self.g.m.world_id))
            # Only one persistent audit event for this due-date processing.
            self.g.m.event(now,'organization_cycle_review',{
                'scheduled_for':row['next_review_date'],
                'reviewed_at':now, 'inbox_count':inbox['total'],
                'items':inbox['items'], 'truncated':inbox['truncated'],
                'desk_drafts_prepared':desk['drafts_prepared'],
                'desk_drafts_cancelled':desk['drafts_cancelled'],
                'api_calls':0, 'action_executed':False,
            })
            return {'status':'reviewed', 'inbox_count':inbox['total'],
                    **self.status()}

    def history(self, limit=20):
        self.g.context()
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('History limit must be 1-100')
        rows = self.g.m.conn.execute("""SELECT id,game_date,payload_json FROM events
            WHERE world_id=? AND event_type='organization_cycle_review'
            AND game_date<=? ORDER BY id DESC LIMIT ?""",
            (self.g.m.world_id,self.g.context()['date'],limit))
        return [{'event_id':r['id'],'game_date':r['game_date'],
                 **json.loads(r['payload_json'])} for r in rows]
