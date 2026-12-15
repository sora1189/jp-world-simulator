"""09-02: control room contact directory, scoped history, voluntary AI chat.

Department contacts are derived from *current* active appointments, never
from character background, film canon or former roles. Requests cannot
trigger world mutations, purchases or command approvals.
"""
from .organization_memory import access_scope
from .dialogue import converse


def _working(e):
    return bool(e and e['entity_type']=='person' and e['entity_id']!='player'
        and e['state'].get('employment')=='active'
        and e['state'].get('alive') is True
        and e['state'].get('organization_id')=='ingen')


def directory(g):
    context=g.context()
    _,es=g.m.snapshot()
    departments=[]
    heads=set()
    for d in sorted(es.values(),key=lambda x:x['entity_id']):
        if not (d['entity_type']=='organization'
                and d['definition'].get('parent_id')=='ingen'):
            continue
        state=d['state']
        pid=state.get('head_id')
        person=es.get(pid) if isinstance(pid,str) else None
        enabled=state.get('status')=='active' and _working(person)
        if enabled: heads.add(pid)
        departments.append({'department_id':d['entity_id'],'name':d['name'],
            'status':state.get('status','unknown'),
            'speaker_id':pid if enabled else None,
            'head_name':person['name'] if enabled else None,
            'contactable':enabled})
    people=[]
    for person in sorted(es.values(),key=lambda x:x['entity_id']):
        if not _working(person): continue
        people.append({'speaker_id':person['entity_id'],'name':person['name'],
            'display_role':'現職の部門責任者' if person['entity_id'] in heads
                else '在職中の職員（現職責任者ではない）',
            'is_department_head':person['entity_id'] in heads})
    candidates=[{'speaker_id':p['entity_id'],'name':p['name']}
        for p in sorted(es.values(),key=lambda x:x['entity_id'])
        if p['entity_type']=='person' and p['entity_id']!='player'
        and not _working(p) and p['state'].get('alive') is not False
        and p['state'].get('employment') in ('unknown','unemployed',None)
        and p['state'].get('organization_id') is None]
    return {'date':context['date'],'site_id':'nublar',
        'desk':{'speaker_id':'advisor',
            'name':'中央管制・経営補佐（仮想窓口）',
            'is_real_employee':False,'contactable':True},
        'departments':departments,'people':people,'candidates':candidates,
        'site_b':{'name':'イスラ・ソルナ／サイトB',
            'mode':'remote_reports_only','map_available':False,
            'contactable':False,'reason':'通信先と実行経路は次工程で検証'},
        'chat_mode':'optional_gemini_read_only',
        'no_automatic_actions':True,'read_only':True,'api_calls':0}


def authorized_speaker(g,speaker_id):
    if type(speaker_id) is not str or len(speaker_id)>80:
        raise ValueError('会話相手IDが不正です。')
    data=directory(g)
    if speaker_id=='advisor': return data['desk']
    for item in data['people']:
        if item['speaker_id']==speaker_id:
            return item
    raise ValueError('現在の世界では、この人物と社内チャットできません。')


def recent_history(g,speaker_id,limit=20):
    authorized_speaker(g,speaker_id)
    if type(limit) is not int or not 1<=limit<=30:
        raise ValueError('履歴件数は1～30です。')
    m=g.m
    has_table=m.conn.execute("""SELECT 1 FROM sqlite_master WHERE
        type='table' AND name='dialogue_memory'""").fetchone()
    if not has_table:
        return {'speaker_id':speaker_id,'messages':[],'read_only':True}
    names={r['name'] for r in m.conn.execute('PRAGMA table_info(dialogue_memory)')}
    if 'invalidated' not in names or 'access_scope' not in names:
        # Legacy unscoped dialogue records cannot be shared with a role UI.
        return {'speaker_id':speaker_id,'messages':[],'read_only':True}
    scope=None if speaker_id=='advisor' else access_scope(g,speaker_id)
    day=g.context()['date']
    records=m.conn.execute("""SELECT game_date,question,reply
      FROM dialogue_memory WHERE world_id=? AND speaker_id=?
      AND invalidated=0 AND game_date<=?
      AND ((? IS NULL AND access_scope IS NULL) OR access_scope=?)
      ORDER BY id DESC LIMIT ?""",
      (m.world_id,speaker_id,day,scope,scope,limit)).fetchall()
    messages=[]
    for row in reversed(records):
        messages.extend((
            {'side':'player','date':row['game_date'],'text':row['question']},
            {'side':'speaker','date':row['game_date'],'text':row['reply']}))
    return {'speaker_id':speaker_id,'messages':messages,'read_only':True}


def chat(g,parser,speaker_id,message,memory=None):
    if type(message) is not str or not 1<=len(message.strip())<=2000:
        raise ValueError('チャットは1～2000文字です。')
    authorized_speaker(g,speaker_id)
    if parser is None:
        raise ValueError('Geminiが未設定です。--gemini-modelで明示して起動してください。')
    return converse(g,parser,speaker_id,message.strip(),memory)
