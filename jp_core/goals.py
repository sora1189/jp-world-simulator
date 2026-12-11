"""07-02A: provisional personal goals and evidence-based progress, no AI writes."""
import json
from .personality import PROFILES, personality

# These are game-design goals, not verified historical intentions.
CATALOG={
    'wu':[('research_progress','段階的な恐竜復元研究の進展',90,'research_completion')],
    'hammond':[('park_vision','恐竜復元事業の実現可能性を検討する',90,'manual_evidence')],
    'muldoon':[('safety_plan','将来の飼育・安全管理条件を整理する',95,'manual_evidence')],
    'arnold':[('operations_plan','研究施設・管制設備の運用条件を整理する',85,'manual_evidence')],
    'nedry':[('work_conditions','システム開発の要件・作業条件を明確にする',90,'manual_evidence'),
             ('compensation','年収75000ドル以上の待遇を確保する',80,'own_salary')]
}

def goal_view(entity,entities):
    """Only own facts and research facts authorized by actual appointment."""
    pid=entity['entity_id']
    state=entity['state']
    if pid not in PROFILES or state.get('employment')!='active' or state.get('alive') is not True or state.get('organization_id')!='ingen':
        raise ValueError('稼働中のInGen人物が必要です。')
    personality(entity)  # Preserve validation of legacy goal overrides.
    if 'personal_goals' in state:
        specs=[('custom_'+str(i+1),label,50,'manual_evidence') for i,label in enumerate(state['personal_goals'])]
    else:
        specs=CATALOG[pid]
    # Import locally: relationships uses permissions, which imports goals.
    from .relationships import scores
    relation=scores(entity,'player')
    strained=relation['conflict']>=60 or relation['trust']<30 or relation['satisfaction']<25
    cooperative=relation['trust']>=75 and relation['satisfaction']>=60 and relation['conflict']<60
    # A relationship goal is situational, not a permanent personality trait.
    if strained:
        specs=[*specs,('relationship_repair','経営責任者との関係・協力条件を改善する',100,'relationship_repair')]
    result=[]
    for gid,label,priority,criterion in specs:
        base_priority=priority
        if gid!='relationship_repair':
            if strained:
                priority=max(0,priority-15)
                if gid=='compensation':
                    priority=min(100,base_priority+15)
            elif cooperative and gid!='compensation':
                priority=min(100,priority+5)
        row={'goal_id':gid,'title':label,'priority':priority,'criterion':criterion,
             'progress':None,'status':'unmeasured','provenance':'game-original / provisional'}
        if criterion=='research_completion':
            dept=entities.get('dept_research',{}).get('state',{})
            if dept.get('status')=='active' and dept.get('head_id')==pid:
                projects=[e for e in entities.values() if e['entity_type']=='research']
                if projects:
                    done=sum(e['state'].get('status')=='completed' for e in projects)
                    row.update(progress=100*done//len(projects),status='achieved' if done==len(projects) else 'active',
                               evidence={'completed_projects':done,'total_projects':len(projects)})
            else:
                row['status']='blocked'
        elif criterion=='own_salary':
            salary=state.get('annual_salary_cents',6000000)
            if type(salary) is not int or salary<=0:
                raise ValueError('Invalid contract salary')
            row.update(progress=min(100,100*salary//7500000),status='achieved' if salary>=7500000 else 'active',
                       evidence={'annual_salary_usd':salary/100,'target_usd':75000})
        if criterion=='relationship_repair':
            row.update(status='active',evidence={'assessment':'relationship_strained',
                'triggered_by':[k for k,condition in (
                    ('conflict',relation['conflict']>=60),('trust',relation['trust']<30),
                    ('satisfaction',relation['satisfaction']<25)) if condition]})
        if priority!=base_priority:
            row.update(base_priority=base_priority,priority_reason='relationship_strained' if strained else 'relationship_cooperative')
        result.append(row)
    return sorted(result,key=lambda r:(-r['priority'],r['goal_id']))

class Goals:
    def __init__(self,gateway):
        self.g=gateway
    def view(self,speaker):
        self.g.context()
        _,es=self.g.m.snapshot()
        if speaker not in es:
            raise ValueError('Unknown person')
        return goal_view(es[speaker],es)
    def review(self,speaker):
        """Persist observed progress only, no goal completion claims from AI."""
        with self.g.m.transaction():
            day=self.g.context()['date']
            goals=self.view(speaker)
            rows=self.g.m.conn.execute("""SELECT payload_json FROM events WHERE world_id=?
                AND event_type='personal_goal_review' AND game_date<=? ORDER BY id DESC""",
                (self.g.m.world_id,day))
            prior=next((p for r in rows if (p:=json.loads(r['payload_json']))['person_id']==speaker),None)
            changed=prior is None or prior['goals']!=goals
            if changed:
                self.g.m.event(day,'personal_goal_review',{'person_id':speaker,'goals':goals})
            return {'date':day,'person_id':speaker,'changed':changed,'goals':goals,'api_calls':0}
