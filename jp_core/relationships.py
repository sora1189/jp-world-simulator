"""Directional, world-scoped relationship state; deterministic approved changes."""
from copy import deepcopy
from .permissions import employee_context

DEFAULT={'trust':50,'respect':50,'satisfaction':50,'conflict':10}
# Provisional game balance, not psychological predictions.
ACTIONS={
    'recognize':{'trust':5,'respect':10,'satisfaction':5},
    'support':{'trust':10,'satisfaction':10,'conflict':-5},
    'disagreement':{'respect':-5,'conflict':10},
    'apologize':{'trust':5,'conflict':-10}
}
LABELS={'recognize':'専門性・貢献を認める','support':'協力・支援の意思を伝える',
        'disagreement':'意見の相違を記録する','apologize':'謝罪・関係修復を試みる'}
FIELDS={'trust':'信頼','respect':'尊敬','satisfaction':'満足','conflict':'対立'}

def pair(gateway,observer,target):
    gateway.context()
    _,entities=gateway.m.snapshot()
    if observer==target:
        raise ValueError('同一人物の関係は指定できません。')
    for pid in (observer,target):
        e=entities.get(pid)
        if not e or e['entity_type']!='person':
            raise ValueError('人物が存在しません。')
        if pid!='player':
            employee_context(gateway.context(),entities,pid)
    return entities

def scores(entity,target):
    relations=entity['state'].get('relationships',{})
    if type(relations) is not dict:
        raise ValueError('Invalid relationships')
    value=relations.get(target,DEFAULT)
    if type(value) is not dict or set(value)!=set(DEFAULT) or any(type(v) is not int or not 0<=v<=100 for v in value.values()):
        raise ValueError('Invalid relationship scores')
    return dict(value)

def describe(value):
    if value['conflict']>=60: return '深刻な対立'
    if value['trust']<30 or value['satisfaction']<25: return '関係悪化'
    if value['trust']>=75 and value['satisfaction']>=60: return '良好な協力関係'
    return '通常の関係'

def inspect(gateway,observer,target):
    entities=pair(gateway,observer,target)
    value=scores(entities[observer],target)
    return {'observer':entities[observer]['name'],'target':entities[target]['name'],
            'recorded':target in entities[observer]['state'].get('relationships',{}),
            'scores':value,'assessment':describe(value)}

def proposal(gateway,observer,target,action):
    if type(action) is not str or action not in ACTIONS:
        raise ValueError('Unknown relationship action')
    entities=pair(gateway,observer,target)
    before=scores(entities[observer],target)
    after={k:max(0,min(100,v+ACTIONS[action].get(k,0))) for k,v in before.items()}
    return {'observer_id':observer,'target_id':target,'action':action,'label':LABELS[action],
            'before':before,'after':after,'fingerprint':gateway.fingerprint()}

def approve(gateway,request):
    """Trusted executive path only. Recompute all deltas; reject stale preview."""
    with gateway.m.transaction():
        current=proposal(gateway,request['observer_id'],request['target_id'],request['action'])
        if current!=request:
            raise ValueError('関係または世界状態が変化しました。再提案してください。')
        if current['before']==current['after']:
            return {'status':'unchanged','scores':current['after']}
        w,entities=gateway.m.snapshot()
        observer=entities[current['observer_id']]
        observer['state'].setdefault('relationships',{})[current['target_id']]=deepcopy(current['after'])
        gateway.m.save(observer)
        gateway.m.event(w['current_date'],'relationship_changed',
                        {k:v for k,v in current.items() if k!='fingerprint'})
        return {'status':'executed','scores':current['after']}

def private_context(gateway,speaker):
    """Only the speaker's own view of the player, never another person's scores."""
    value=inspect(gateway,speaker,'player')
    return {'対象':'経営責任者','関係':value['assessment'],
            '指標':{FIELDS[k]:v for k,v in value['scores'].items()},
            '注記':'暫定ゲーム指標。数値や内部状態を直接読み上げず、態度に反映する。'}
