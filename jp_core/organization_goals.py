"""07-03A: provisional organization goals and explicit, evidence-based reviews.

Goals describe intentions, never permissions or executable instructions. The
catalog is code-defined; reviews use the existing event store without migration.
"""
import json


# Game-design assumptions, not historical company policies. Company goals are
# deliberately not declared achieved merely because a child goal is achieved.
CATALOG = {
    'ingen': (
        ('restoration_feasibility', '恐竜復元事業の実現可能性を検証する', 90, None),
        ('operating_foundation', '継続的に事業を進める経営基盤を整える', 90, None),
        ('safe_park_plan', '安全なパーク運営に向けた条件を整える', 95, None),
    ),
    'dept_research': (
        ('research_progress', '段階的な恐竜復元研究を進める', 90, 'restoration_feasibility'),
    ),
    'dept_finance': (
        ('finance_plan', '研究・事業計画に必要な資金計画を整理する', 90, 'operating_foundation'),
    ),
    'dept_admin': (
        ('staffing_plan', '業務に必要な人員・役割・採用条件を整理する', 85, 'operating_foundation'),
    ),
    'dept_construction': (
        ('facility_plan', '研究・飼育・来園者施設の整備条件を整理する', 85, 'safe_park_plan'),
    ),
    'dept_security': (
        ('security_plan', '警備・事故防止・緊急対応の条件を整理する', 95, 'safe_park_plan'),
    ),
    'dept_care': (
        ('animal_care_plan', '生物の飼育・健康管理に必要な条件を整理する', 95, 'safe_park_plan'),
    ),
    'dept_logistics': (
        ('supply_plan', '研究・建設に必要な資材の調達条件を整理する', 85, 'operating_foundation'),
    ),
    'dept_control': (
        ('operations_plan', '施設・管制設備の安定稼働に必要な条件を整理する', 85, 'operating_foundation'),
    ),
    'dept_tourism': (
        ('visitor_plan', '来園者の受入れと広報の条件を整理する', 80, 'safe_park_plan'),
    ),
}
RESEARCH_PROJECTS = (
    'research_specimen', 'research_ancient_dna', 'research_sequence',
    'research_genome', 'research_embryo', 'research_hatch',
)


def organization_goal_view(entities, scope):
    """Current executive view, including goals of not-yet-established departments."""
    entity = entities.get(scope)
    if (scope not in CATALOG or not entity or entity['entity_type'] != 'organization'
            or (scope != 'ingen' and entity['definition'].get('parent_id') != 'ingen')):
        raise ValueError('有効なInGen組織・部門IDを指定してください。')
    state = entity['state']
    company_active = entities['ingen']['state'].get('active') is True
    head_id = 'player' if scope == 'ingen' else state.get('head_id')
    head = entities.get(head_id, {})
    head_state = head.get('state', {})
    head_valid = (head.get('entity_type') == 'person'
                  and head_state.get('employment') == 'active'
                  and head_state.get('alive') is True
                  and (scope == 'ingen' or (head_id != 'player'
                       and head_state.get('organization_id') == 'ingen')))
    status = ('active' if company_active else 'inactive') if scope == 'ingen' else state.get('status', 'unknown')
    blocked = []
    if not company_active:
        blocked.append('company_inactive')
    if scope != 'ingen' and status != 'active':
        blocked.append('department_not_active')
    if not head_valid:
        blocked.append('responsible_person_unavailable')

    goals = []
    for goal_id, title, priority, parent in CATALOG[scope]:
        research = scope == 'dept_research' and goal_id == 'research_progress'
        goal = {
            'goal_id': goal_id, 'title': title, 'priority': priority,
            'parent_goal': {'scope': 'ingen', 'goal_id': parent} if parent else None,
            'criterion': 'research_completion' if research else 'manual_evidence',
            'completion_condition': ('指定された6件の恐竜復元研究がすべて完了していること'
                                     if research else '達成条件・検証方法は未定義'),
            'progress': None, 'status': 'blocked' if blocked else 'unmeasured',
            'provenance': 'game-original / provisional',
        }
        if blocked:
            goal['blocked_reasons'] = list(blocked)
        if research:
            projects = [entities.get(pid) for pid in RESEARCH_PROJECTS]
            if all(p and p['entity_type'] == 'research' for p in projects):
                done = sum(p['state'].get('status') == 'completed' for p in projects)
                # Evidence remains true even if a department is temporarily blocked.
                goal['progress'] = 100 * done // len(RESEARCH_PROJECTS)
                goal['evidence'] = {'completed_projects': done, 'total_projects': len(RESEARCH_PROJECTS)}
                if not blocked:
                    goal['status'] = 'achieved' if done == len(RESEARCH_PROJECTS) else 'active'
            else:
                goal['evidence_missing'] = True
        goals.append(goal)
    return {
        'scope': scope, 'name': entity['name'], 'organization_status': status,
        'responsible_person_id': head_id if head_valid else None,
        'goals': sorted(goals, key=lambda g: (-g['priority'], g['goal_id'])),
    }


class OrganizationGoals:
    def __init__(self, gateway):
        self.g = gateway

    def view(self, scope):
        self.g.context()
        return organization_goal_view(self.g.m.snapshot()[1], scope)

    def _views(self, entities):
        return [organization_goal_view(entities, scope) for scope in CATALOG
                if scope in entities and (scope == 'ingen'
                    or (entities[scope]['entity_type'] == 'organization'
                        and entities[scope]['definition'].get('parent_id') == 'ingen'))]

    def list(self):
        self.g.context()
        return self._views(self.g.m.snapshot()[1])

    def visible(self, speaker):
        """All staff see company intentions; only actual heads see department goals."""
        context = self.g.context()
        entities = self.g.m.snapshot()[1]
        if speaker == 'advisor':
            return self._views(entities)
        from .permissions import employee_context
        employee_context(context, entities, speaker)  # Validate employment and life status.
        scopes = ['ingen'] + [scope for scope in CATALOG if scope != 'ingen'
                              and scope in entities
                              and entities[scope]['entity_type'] == 'organization'
                              and entities[scope]['definition'].get('parent_id') == 'ingen'
                              and entities[scope]['state'].get('status') == 'active'
                              and entities[scope]['state'].get('head_id') == speaker]
        return [organization_goal_view(entities, scope) for scope in scopes]

    def history(self, scope, limit=20):
        self.view(scope)  # Executive authorization and scope validation, even if inactive.
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('履歴件数は1～100の整数です。')
        rows = self.g.m.conn.execute("""SELECT id,game_date,payload_json FROM events
            WHERE world_id=? AND event_type='organization_goal_review' AND game_date<=?
            AND json_extract(payload_json,'$.scope')=? ORDER BY id DESC LIMIT ?""",
            (self.g.m.world_id, self.g.context()['date'], scope, limit))
        return [{'event_id': row['id'], 'game_date': row['game_date'],
                 **json.loads(row['payload_json'])} for row in rows]

    def review(self, scope):
        """Explicit observation only; unchanged reviews add no event or AI request."""
        with self.g.m.transaction():
            current = self.view(scope)
            prior = self.history(scope, 1)
            changed = not prior or prior[0]['snapshot'] != current
            day = self.g.context()['date']
            if changed:
                self.g.m.event(day, 'organization_goal_review', {'scope': scope, 'snapshot': current})
            return {'date': day, 'scope': scope, 'changed': changed,
                    'snapshot': current, 'api_calls': 0}
