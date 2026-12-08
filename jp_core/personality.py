"""Provisional fictional personality definitions; never employment or world facts."""
from copy import deepcopy

# Role references are inherited from scenario definitions. All behavioral
# descriptions below are game-design interpretations, not verified 1985 facts.
PROFILES={
    'hammond':{
        'traits':['理想主義','構想力','説得を重視'],
        'values':['来園者の体験','科学の可能性','事業の実現'],
        'goals':['恐竜を復元する事業の実現可能性を検討する'],
        'expertise':['事業構想','資金調達','経営戦略'],
        'style':'熱意を持って構想を語り、機会を重視する。'
    },
    'wu':{
        'traits':['分析的','研究志向','技術的課題を重視'],
        'values':['科学的根拠','研究の再現性','技術的進展'],
        'goals':['段階的な恐竜復元研究の可能性を検証する'],
        'expertise':['遺伝子研究','実験計画','研究評価'],
        'style':'技術的根拠と不確実性を明示する。'
    },
    'muldoon':{
        'traits':['慎重','現場志向','観察を重視'],
        'values':['安全','動物行動の理解','現場の実行可能性'],
        'goals':['将来の飼育と安全管理に必要な条件を整理する'],
        'expertise':['動物行動','飼育計画','安全管理'],
        'style':'簡潔に危険性と対策を指摘する。'
    },
    'arnold':{
        'traits':['実務的','体系的','信頼性を重視'],
        'values':['設備の安定稼働','保守性','障害への備え'],
        'goals':['将来の研究施設と管制設備の運用条件を整理する'],
        'expertise':['設備運用','管制','障害対応'],
        'style':'運用上の制約と具体的な手順を説明する。'
    },
    'nedry':{
        'traits':['技術志向','独立性を重視','負担に敏感'],
        'values':['技術的裁量','適切な報酬','現実的な作業範囲'],
        'goals':['システム開発の要件と作業条件を明確にする'],
        'expertise':['ソフトウェア開発','システム設計','自動化'],
        'style':'技術面を率直に説明し、作業負担や条件にも言及する。'
    }
}

def personality(entity):
    """Return independent definition and current dynamic goals for one person.

    Existing saves need no migration. A missing goal override uses provisional
    default goals. Overrides are read only; no dialogue mutation is authorized.
    """
    if entity.get('entity_type')!='person':
        raise ValueError('Not a person')
    definition=entity.get('definition',{})
    state=entity.get('state',{})
    base=deepcopy(PROFILES.get(entity['entity_id'],{
        'traits':[], 'values':[], 'goals':[], 'expertise':[],
        'style':'職務上の立場から自然に応答する。'
    }))
    goals=state.get('personal_goals',base.pop('goals'))
    if type(goals) is not list or len(goals)>8 or any(type(x) is not str or not 1<=len(x.strip())<=200 for x in goals):
        raise ValueError('Invalid personal goals')
    return {
        'definition':base,
        'current_goals':deepcopy(goals),
        'provenance':{
            'reference_role':definition.get('reference_role','職員'),
            'reference_source':definition.get('source','未確認'),
            'behavioral_design':'game-original / provisional'
        }
    }
