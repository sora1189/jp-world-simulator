"""07-03D: audited, non-executing cross-department coordination requests.

A request is an information/cooperation proposal, NOT authorization to acquire
resources, start projects, change staffing, or complete a department plan.
"""
import json
from uuid import uuid4

from .department_plans import DepartmentPlans
from .organization_goals import CATALOG, OrganizationGoals


def _validate_scope(scope):
    if type(scope) is not str or scope not in CATALOG or scope == 'ingen':
        raise ValueError('有効なInGen部門IDを指定してください。')


class DepartmentRequests:
    def __init__(self, gateway):
        self.g = gateway
        self.plans = DepartmentPlans(gateway)
        self.goals = OrganizationGoals(gateway)

    def _target(self, target):
        _validate_scope(target)
        view = self.goals.view(target)
        if view['organization_status'] != 'active':
            raise ValueError('依頼先の部門が稼働していません。')
        return view

    def preview(self, source, target, task_id):
        """Prepare a bounded information request from an existing valid plan."""
        _validate_scope(source)
        if source == target:
            raise ValueError('同一部門への依頼は対象外です。')
        if type(task_id) is not str or not task_id.startswith('step-'):
            raise ValueError('有効な作業番号を指定してください。')
        target_view = self._target(target)
        source_plan = self.plans.current(source)
        source_view = self.goals.view(source)
        if (not source_plan or source_plan['stale']
                or source_plan['status'] != 'proposed'
                or source_plan['selected'] is None
                or source_view['organization_status'] != 'active'
                or source_view['responsible_person_id'] != source_plan['head_id']):
            raise ValueError('依頼元に有効な部門計画と責任者が必要です。')
        selected_steps = source_plan['decision']['steps']
        try:
            index = int(task_id[5:])
        except ValueError:
            raise ValueError('有効な作業番号を指定してください。') from None
        if str(index) != task_id[5:] or not 1 <= index <= len(selected_steps):
            raise ValueError('作業が現在の計画に存在しません。')
        # Deliberately do not share source finances, contracts, relationship
        # history, or executable option payload with the other department.
        return {
            'source': source,
            'target': target,
            'source_head_id': source_plan['head_id'],
            'source_plan_id': source_plan['plan_id'],
            'source_goal_id': source_plan['selected']['goal_id'],
            'task_id': task_id,
            'task_title': selected_steps[index-1],
            'request_kind': 'information_and_coordination',
            'recipient_head_id': target_view['responsible_person_id'],
            'delivery': 'ready' if target_view['responsible_person_id'] else 'awaiting_head',
            'action_executed': False,
        }

    def _events(self):
        rows = self.g.m.conn.execute("""SELECT id,game_date,event_type,payload_json
            FROM events WHERE world_id=? AND game_date<=?
            AND event_type IN ('department_request_sent','department_request_response')
            ORDER BY id""", (self.g.m.world_id, self.g.context()['date']))
        return [{'event_id': row['id'], 'game_date': row['game_date'],
                 'event_type': row['event_type'], **json.loads(row['payload_json'])}
                for row in rows]

    def list(self, scope=None, limit=20):
        self.g.context()
        if scope is not None:
            _validate_scope(scope)
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('依頼履歴の件数は1～100です。')
        items = {}
        for event in self._events():
            request_id = event['request_id']
            if event['event_type'] == 'department_request_sent':
                items[request_id] = {
                    'request_id': request_id, 'sent_event_id': event['event_id'],
                    'game_date': event['game_date'], 'request': event['request'],
                    'status': 'pending', 'response': None,
                }
            elif request_id in items:
                items[request_id]['status'] = event['status']
                items[request_id]['response'] = {
                    'head_id': event['head_id'], 'game_date': event['game_date'],
                    'event_id': event['event_id'],
                }
        filtered = [x for x in items.values() if scope is None
                    or scope in (x['request']['source'], x['request']['target'])]
        filtered.sort(key=lambda item: item['sent_event_id'], reverse=True)
        return filtered[:limit]

    def _get(self, request_id):
        if type(request_id) is not str or not request_id:
            raise ValueError('依頼IDを指定してください。')
        # Query all IDs without the display limit.
        for item in self.list():
            if item['request_id'] == request_id:
                return item
        # List is bounded to 20, so use raw event scan for older requests.
        events = self._events()
        sent = next((event for event in events
                     if event['request_id'] == request_id
                     and event['event_type'] == 'department_request_sent'), None)
        if sent is None:
            raise ValueError('依頼IDが存在しません。')
        response = next((event for event in reversed(events)
                         if event['request_id'] == request_id
                         and event['event_type'] == 'department_request_response'), None)
        return {'request_id': request_id, 'request': sent['request'],
                'status': response['status'] if response else 'pending'}

    def send(self, preview):
        if type(preview) is not dict or set(preview) != {
                'source', 'target', 'source_head_id', 'source_plan_id',
                'source_goal_id', 'task_id', 'task_title', 'request_kind',
                'recipient_head_id', 'delivery', 'action_executed'}:
            raise ValueError('依頼プレビューの形式が不正です。')
        with self.g.m.transaction():
            current = self.preview(preview['source'], preview['target'], preview['task_id'])
            if current != preview:
                raise ValueError('依頼元の計画、部門、責任者が変わりました。再確認してください。')
            # Avoid repeated requests for the same plan/task/target even after
            # a response: the source must issue a new plan to restart.
            for item in self.list(limit=100):
                old = item['request']
                if (old['source_plan_id'] == current['source_plan_id']
                    and old['source'] == current['source']
                    and old['target'] == current['target']
                    and old['task_id'] == current['task_id']):
                    return {'status': 'unchanged', 'request_id': item['request_id'],
                            'action_executed': False}
            # Scan unbounded historical records to prevent duplicates beyond 100.
            for event in self._events():
                if event['event_type'] != 'department_request_sent':
                    continue
                old = event['request']
                if (old['source_plan_id'] == current['source_plan_id']
                    and old['source'] == current['source']
                    and old['target'] == current['target']
                    and old['task_id'] == current['task_id']):
                    return {'status': 'unchanged', 'request_id': event['request_id'],
                            'action_executed': False}
            request_id = uuid4().hex
            day = self.g.context()['date']
            self.g.m.event(day, 'department_request_sent',
                {'request_id': request_id, 'request': current})
            return {'status': 'pending', 'request_id': request_id,
                    'delivery': current['delivery'], 'action_executed': False}

    def respond(self, request_id, decision):
        if decision not in ('accept', 'decline') or type(decision) is not str:
            raise ValueError('回答はacceptまたはdeclineです。')
        with self.g.m.transaction():
            item = self._get(request_id)
            if item['status'] != 'pending':
                raise ValueError('この依頼はすでに処理されています。')
            request = item['request']
            # A changed plan or head revokes authority of the source request.
            try:
                latest = self.preview(request['source'], request['target'],
                                      request['task_id'])
                valid = all(latest[key] == request[key] for key in (
                    'source', 'target', 'source_head_id', 'source_plan_id',
                    'source_goal_id', 'task_id', 'task_title', 'request_kind'))
            except ValueError:
                valid = False
            try:
                recipient = self._target(request['target'])['responsible_person_id']
            except ValueError:
                valid = False
                recipient = None
            if not valid:
                status, head = 'stale', None
            elif recipient is None:
                raise ValueError('依頼先に有効な部門責任者がいません。')
            else:
                status, head = ('accepted' if decision == 'accept' else 'declined'), recipient
            self.g.m.event(self.g.context()['date'], 'department_request_response', {
                'request_id': request_id, 'head_id': head, 'status': status,
                'action_executed': False,
            })
            return {'request_id': request_id, 'status': status,
                    'recipient_head_id': head, 'action_executed': False}
