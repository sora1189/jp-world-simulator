"""07-03E: executive review of bounded department budget requests.

Approving an estimate is NOT a transfer, encumbrance, purchasing order,
or authorization for autonomous execution. Actual spending still requires
the established separately approved command gateway.
"""
import json
from uuid import uuid4

from .department_plans import DepartmentPlans
from .organization_goals import CATALOG, OrganizationGoals


class BudgetRequests:
    def __init__(self, gateway):
        self.g = gateway
        self.plans = DepartmentPlans(gateway)
        self.goals = OrganizationGoals(gateway)

    def preview(self, scope):
        if type(scope) is not str or scope == 'ingen' or scope not in CATALOG:
            raise ValueError('有効な部門IDを指定してください。')
        plan = self.plans.current(scope)
        view = self.goals.view(scope)
        if (not plan or plan['stale'] or plan['status'] != 'proposed'
                or view['organization_status'] != 'active'
                or view['responsible_person_id'] != plan['head_id']):
            raise ValueError('現在有効な部門計画と責任者が必要です。')
        selected = plan['selected']
        if not selected or selected.get('kind') != 'executive_request':
            raise ValueError('この部門計画には数値で検証できる予算要求がありません。')
        cents = selected.get('cost_cents')
        command = selected.get('option', {}).get('command')
        if (type(cents) is not int or cents <= 0
                or type(command) is not dict
                or command.get('action') not in ('buy_stock', 'start')):
            raise ValueError('予算の根拠となる既存の業務候補が無効です。')
        funds = self.g.context()['cash_cents']
        return {
            'scope': scope, 'head_id': plan['head_id'],
            'source_plan_id': plan['plan_id'],
            'option_id': selected['id'], 'goal_id': selected['goal_id'],
            'title': selected['title'], 'estimated_cost_cents': cents,
            'estimated_cost_usd': f'{cents / 100:.2f}',
            'available_cash_cents': funds,
            'affordable_at_preview': funds >= cents,
            'pricing_basis': 'existing_deterministic_option',
            'reservation_cents': 0, 'action_executed': False,
        }

    def _events(self):
        day = self.g.context()['date']
        rows = self.g.m.conn.execute("""SELECT id,game_date,event_type,payload_json
            FROM events WHERE world_id=? AND game_date<=?
            AND event_type IN ('department_budget_requested','department_budget_decided')
            ORDER BY id""", (self.g.m.world_id, day))
        return [{'event_id': row['id'], 'game_date': row['game_date'],
                 'type': row['event_type'], **json.loads(row['payload_json'])}
                for row in rows]

    def list(self, scope=None, limit=20):
        self.g.context()
        if scope is not None and (type(scope) is not str or scope == 'ingen' or scope not in CATALOG):
            raise ValueError('有効な部門IDを指定してください。')
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('履歴件数は1～100の整数です。')
        items = {}
        for event in self._events():
            request_id = event['request_id']
            if event['type'] == 'department_budget_requested':
                items[request_id] = {
                    'request_id': request_id, 'event_id': event['event_id'],
                    'game_date': event['game_date'],
                    'request': event['request'], 'status': 'pending', 'decision': None,
                }
            elif request_id in items:
                items[request_id]['status'] = event['status']
                items[request_id]['decision'] = {
                    'game_date': event['game_date'], 'event_id': event['event_id'],
                    'actor_id': event['actor_id'], 'reason': event['reason'],
                }
        result = [item for item in items.values()
                  if scope is None or item['request']['scope'] == scope]
        result.sort(key=lambda x: x['event_id'], reverse=True)
        return result[:limit]

    def _get(self, request_id):
        if type(request_id) is not str or not request_id:
            raise ValueError('予算要求IDを指定してください。')
        events = self._events()
        request = next((e for e in events if e['type'] == 'department_budget_requested'
                        and e['request_id'] == request_id), None)
        if not request:
            raise ValueError('指定された予算要求が存在しません。')
        decided = next((e for e in reversed(events) if e['type'] == 'department_budget_decided'
                        and e['request_id'] == request_id), None)
        return {'request_id': request_id, 'request': request['request'],
                'status': decided['status'] if decided else 'pending'}

    def submit(self, preview):
        if (type(preview) is not dict or set(preview) != {
                'scope','head_id','source_plan_id','option_id','goal_id',
                'title','estimated_cost_cents','estimated_cost_usd',
                'available_cash_cents','affordable_at_preview',
                'pricing_basis','reservation_cents','action_executed'}):
            raise ValueError('予算要求の形式が不正です。')
        with self.g.m.transaction():
            current = self.preview(preview['scope'])
            if current != preview:
                raise ValueError('計画、費用、資金残高または責任者が変化しました。再確認してください。')
            for event in self._events():
                if event['type'] != 'department_budget_requested':
                    continue
                old = event['request']
                if (old['scope'] == current['scope']
                        and old['source_plan_id'] == current['source_plan_id']
                        and old['option_id'] == current['option_id']):
                    return {'status': 'unchanged', 'request_id': event['request_id'],
                            'action_executed': False}
            request_id = uuid4().hex
            self.g.m.event(self.g.context()['date'], 'department_budget_requested',
                           {'request_id': request_id, 'request': current})
            return {'status': 'pending', 'request_id': request_id,
                    'action_executed': False, 'reservation_cents': 0}

    def decide(self, request_id, decision, reason=''):
        if type(decision) is not str or decision not in ('approve', 'reject'):
            raise ValueError('判断はapproveまたはrejectです。')
        if type(reason) is not str or len(reason) > 300:
            raise ValueError('理由は300文字以内です。')
        with self.g.m.transaction():
            # context() guarantees current player/executive authority.
            funds = self.g.context()['cash_cents']
            item = self._get(request_id)
            if item['status'] != 'pending':
                raise ValueError('この予算要求はすでに処理されています。')
            saved = item['request']
            try:
                current = self.preview(saved['scope'])
                fresh = all(current[k] == saved[k] for k in (
                    'scope','head_id','source_plan_id','option_id','goal_id',
                    'title','estimated_cost_cents','pricing_basis'))
            except ValueError:
                fresh = False
            if not fresh:
                status = 'stale'
            elif decision == 'approve' and funds < saved['estimated_cost_cents']:
                raise ValueError('現在の残高では予算要求を承認できません。')
            else:
                status = 'approved' if decision == 'approve' else 'rejected'
            self.g.m.event(self.g.context()['date'], 'department_budget_decided',
                           {'request_id': request_id, 'status': status,
                            'actor_id': 'player', 'reason': reason.strip(),
                            'cash_cents_at_decision': funds,
                            'action_executed': False, 'reservation_cents': 0})
            return {'request_id': request_id, 'status': status,
                    'action_executed': False, 'reservation_cents': 0,
                    'note': 'これは予算審査の決定記録です。資金移動・購入・実行は行っていません。'}
