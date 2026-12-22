"""Phase 07-14: read-only world audit for long-running autonomous simulations.

Checks invariants without repairing, calling AI, writing save state, or
executing administrative decisions. Reports are world-scoped and bounded.
"""
import json
from datetime import date


class WorldAudit:
    def __init__(self,gateway):
        self.g=gateway
        self.m=gateway.m

    def run(self, max_findings=100):
        if type(max_findings) is not int or not 1<=max_findings<=1000:
            raise ValueError('max_findings must be 1..1000 (integer)')
        world, entities=self.m.snapshot()
        today=world['current_date']
        conn=self.m.conn
        world_id=self.m.world_id
        findings=[]
        finding_count=0
        examined=0

        def issue(code,detail):
            nonlocal finding_count
            finding_count+=1
            if len(findings)<max_findings:
                findings.append({'code':code,'detail':detail})

        if 'ingen' not in entities:
            issue('company_missing','InGen entity absent')
        else:
            company=entities['ingen']['state']
            if type(company.get('cash_cents')) is not int or company['cash_cents']<0:
                issue('invalid_cash','company cash_cents must be nonnegative integer')
            if type(company.get('staff_count')) is not int or company['staff_count']<1:
                issue('invalid_headcount','company staff_count must be positive integer')
            inventory=company.get('inventory',{})
            if not isinstance(inventory,dict):
                issue('invalid_inventory','inventory must be a dictionary')
            else:
                for key,value in sorted(inventory.items()):
                    if type(value) is not int or value<0:
                        issue('invalid_inventory',str(key))

        # A single world may contain many independent entity types, but
        # running project seats cannot exceed the game headcount capacity.
        seats=0
        for entity in entities.values():
            examined+=1
            state=entity['state']
            if (entity['entity_type'] in ('research','facility')
                and state.get('status') in ('running','building')):
                allocated=state.get('assigned_staff',0)
                if type(allocated) is not int or allocated<0:
                    issue('invalid_project_staff',entity['entity_id'])
                else:
                    seats+=allocated
                progress=state.get('progress',0)
                if type(progress) is not int or not 0<=progress<=100:
                    issue('invalid_project_progress',entity['entity_id'])
        if ('ingen' in entities and
            type(entities['ingen']['state'].get('staff_count')) is int and
            seats>max(0,entities['ingen']['state']['staff_count']-1)):
            issue('project_seat_overallocation',f'{seats} project seats')

        # Event IDs are only meaningful within an owning world: verify parent
        # relations by joining the referenced event against the *same* world.
        rows=conn.execute("""SELECT id,game_date,event_type,payload_json
            FROM events WHERE world_id=? ORDER BY id""",(world_id,)).fetchall()
        indexed={r['id']:r for r in rows}
        cycles={}
        accounting={}
        for row in rows:
            examined+=1
            ev_id=row['id']
            day=row['game_date']
            kind=row['event_type']
            try:
                if date.fromisoformat(day).isoformat()!=day or day>today:
                    issue('invalid_event_date',str(ev_id))
            except (TypeError,ValueError):
                issue('invalid_event_date',str(ev_id))
            if kind in ('world_incident_daily_cycle','causal_history_daily_cycle'):
                key=(day,kind)
                cycles[key]=cycles.get(key,0)+1
            if kind=='daily_accounting':
                accounting[day]=accounting.get(day,0)+1
            try:
                payload=json.loads(row['payload_json'])
            except (TypeError,ValueError):
                issue('invalid_event_json',str(ev_id))
                continue
            if not isinstance(payload,dict):
                issue('invalid_event_payload',str(ev_id))
                continue
            if kind.startswith('causal_') and kind not in (
                    'causal_history_setting','causal_history_daily_cycle'):
                parent=payload.get('parent_event_id')
                if type(parent) is not int or parent not in indexed or parent>=ev_id:
                    issue('invalid_causal_parent',str(ev_id))
            if kind=='causal_implication_observed':
                parent=indexed.get(payload.get('parent_event_id'))
                if parent is None or parent['event_type']!='world_incident_opened':
                    issue('causal_root_not_incident',str(ev_id))
            if kind=='causal_arc_closed':
                parent=indexed.get(payload.get('parent_event_id'))
                if parent is None or parent['event_type']!='world_incident_resolved':
                    issue('causal_resolution_not_incident',str(ev_id))

        for (day,kind),count in sorted(cycles.items()):
            if count>1:
                issue('duplicate_daily_cycle',f'{day} {kind} x{count}')
        for day,count in sorted(accounting.items()):
            if count>1:
                issue('duplicate_daily_accounting',f'{day} x{count}')

        # Read-only consistency check for optional persisted 07-13 arcs.
        has_arcs=bool(conn.execute("""SELECT 1 FROM sqlite_master
            WHERE type='table' AND name='causal_story_arcs'""").fetchone())
        arcs_count=0
        if has_arcs:
            for arc in conn.execute("""SELECT * FROM causal_story_arcs
                    WHERE world_id=?""",(world_id,)):
                examined+=1
                arcs_count+=1
                root=indexed.get(arc['root_event_id'])
                if root is None or root['event_type']!='world_incident_opened':
                    issue('arc_missing_root',f"{arc['rule_id']}:{arc['subject_id']}")
                else:
                    try:
                        payload=json.loads(root['payload_json'])
                        if (payload.get('rule_id')!=arc['rule_id'] or
                            payload.get('subject_id')!=arc['subject_id'] or
                            payload.get('occurrences',1)!=arc['occurrence']):
                            issue('arc_root_mismatch',str(arc['root_event_id']))
                    except (TypeError,ValueError,AttributeError):
                        issue('arc_root_invalid',str(arc['root_event_id']))
                if arc['status']=='closed':
                    resolution=indexed.get(arc['resolution_event_id'])
                    if resolution is None or resolution['event_type']!='world_incident_resolved':
                        issue('arc_missing_resolution',str(arc['root_event_id']))
                if arc['choice_event_id'] is not None:
                    choice=indexed.get(arc['choice_event_id'])
                    if choice is None or choice['event_type']!='causal_history_choice_recorded':
                        issue('arc_missing_choice',str(arc['root_event_id']))

        return {'world_id':world_id,'game_date':today,
                'status':'pass' if not findings else 'findings',
                'findings':findings,'findings_truncated':finding_count>max_findings,
                'total_findings':finding_count,
                'entities_examined':len(entities),'events_examined':len(rows),
                'arcs_examined':arcs_count,'checks_completed':examined,
                'action_executed':False,'api_calls':0,'read_only':True}
