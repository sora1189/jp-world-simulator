"""07-03C: conservative, evidence-based department work allocation suggestions.

07-06 tracks explicitly enrolled department members and internal desk busy
state. Discussion proposals remain non-binding and reserve no capacity.
"""
import json
from copy import deepcopy
from hashlib import sha256
from uuid import uuid4

from .department_plans import DepartmentPlans
from .organization_goals import CATALOG
from .personality import personality


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def candidates(gateway, scope):
    """Return an optional discussion roster, not department membership."""
    gateway.context()
    if scope not in CATALOG or scope == 'ingen':
        raise ValueError('部門IDを指定してください。')
    _, es = gateway.m.snapshot()
    # New 07-06 roster is authoritative only for explicitly registered staff.
    from .staff_operations import StaffOperations
    registered={m['person_id']:m for m in StaffOperations(gateway).roster()}
    roster = []
    heads = {
        e['state'].get('head_id'): e['entity_id']
        for e in es.values()
        if e['entity_type'] == 'organization'
        and e['definition'].get('parent_id') == 'ingen'
        and e['state'].get('status') == 'active'
        and e['state'].get('head_id')
    }
    for pid, e in sorted(es.items()):
        if pid == 'player' or e['entity_type'] != 'person':
            continue
        state = e['state']
        if state.get('employment') != 'active' or state.get('alive') is not True or state.get('organization_id') != 'ingen':
            continue
        other = heads.get(pid)
        membership=registered.get(pid)
        if other is not None and other != scope:
            continue  # Never silently pull an appointed head from another unit.
        if membership is not None and membership['scope'] != scope:
            continue  # Explicit 07-06 membership is exclusive.
        roster.append({
            'person_id': pid, 'name': e['name'],
            'capacity': ('busy' if membership['busy'] else 'available') if membership else 'unknown',
            'department_membership': membership['scope'] if membership else 'not_recorded',
            'role': 'current_head' if other == scope else 'candidate_only',
            'expertise': personality(e)['definition']['expertise'],
        })
    return roster


class WorkAllocation:
    def __init__(self, gateway):
        self.g = gateway
        self.plans = DepartmentPlans(gateway)

    def options(self, scope):
        if scope not in CATALOG or scope == 'ingen':
            raise ValueError('部門IDを指定してください。')
        plan = self.plans.current(scope)
        roster = candidates(self.g, scope)
        if not plan or plan['stale'] or plan['status'] != 'proposed' or not plan['selected']:
            return {'scope': scope, 'source_plan_id': None,
                    'status': 'plan_required', 'tasks': [], 'candidates': roster,
                    'staff_capacity': 'unknown'}
        department = self.plans.options(scope)
        if not department['head_id'] or department['head_id'] != plan['head_id']:
            return {'scope': scope, 'source_plan_id': None,
                    'status': 'plan_required', 'tasks': [], 'candidates': roster,
                    'staff_capacity': 'unknown'}
        # AI text is only a suggested step title, never a command or evidence
        # that this work has happened.
        tasks = [{'task_id': 'step-'+str(i+1), 'title': step, 'status': 'proposed_only',
                  'source_option_id': plan['selected']['id']}
                 for i, step in enumerate(plan['decision']['steps'])]
        return {'scope': scope, 'source_plan_id': plan['plan_id'],
                'head_id': plan['head_id'], 'status': 'planning',
                'tasks': tasks, 'candidates': roster,
                'staff_capacity': 'unknown'}

    def history(self, scope, limit=20):
        self.g.context()
        if scope not in CATALOG or scope == 'ingen' or type(limit) is not int or not 1<=limit<=100:
            raise ValueError('Invalid allocation history request')
        rows = self.g.m.conn.execute("""SELECT id, game_date, payload_json FROM events
            WHERE world_id=? AND event_type='department_allocation_proposal'
            AND game_date<=? ORDER BY id DESC""",
            (self.g.m.world_id, self.g.context()['date']))
        result=[]
        for row in rows:
            data=json.loads(row['payload_json'])
            if data['scope']==scope:
                result.append({'event_id':row['id'], 'game_date':row['game_date'], **data})
                if len(result)>=limit:
                    break
        return result

    def preview(self, scope, task_id, person_id):
        current=self.options(scope)
        if current['status']!='planning':
            raise ValueError('有効な部門計画が必要です。')
        task=next((x for x in current['tasks'] if x['task_id']==task_id), None)
        member=next((x for x in current['candidates'] if x['person_id']==person_id), None)
        if task is None or member is None:
            raise ValueError('選択された作業または候補者は現在利用できません。')
        if member['role']=='current_head':
            role='responsible_head'
        else:
            role='potential_support'
        return {'scope':scope, 'source_plan_id':current['source_plan_id'],
                'head_id':current['head_id'], 'task':deepcopy(task),
                'person':deepcopy(member), 'role':role, 'effect':'discussion_only',
                'signature':sha256(_json(current).encode()).hexdigest()}

    def record(self, preview):
        """Explicit executive confirmation writes a non-binding record only."""
        if type(preview) is not dict or set(preview)!={'scope','source_plan_id','head_id','task','person','role','effect','signature'}:
            raise ValueError('Invalid allocation preview')
        with self.g.m.transaction():
            current=self.preview(preview['scope'],preview['task']['task_id'],
                                 preview['person']['person_id'])
            if current!=preview:
                raise ValueError('計画・人員・部門状況が変化しました。再確認してください。')
            previous=self.history(preview['scope'],1)
            # Repeating identical review should not create fictitious new work.
            comparable={k:v for k,v in preview.items() if k!='signature'}
            if previous and previous[0].get('proposal')==comparable:
                return {'status':'unchanged','record_id':previous[0]['record_id'],
                        'action_executed':False}
            record_id=uuid4().hex
            day=self.g.context()['date']
            self.g.m.event(day,'department_allocation_proposal',{
                'record_id':record_id,'scope':preview['scope'], 'proposal':comparable,
                'status':'discussion_recorded','action_executed':False,
            })
            return {'status':'discussion_recorded','record_id':record_id,
                    'action_executed':False}
